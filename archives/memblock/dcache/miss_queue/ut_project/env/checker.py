"""Independent protocol checker and obligation ledger for MissQueue.

The checker is fed only immutable transaction snapshots captured by the
environment monitors (or explicitly injected in self-tests).  It never reads
live DUT outputs to build an expected value.  Field-level comparisons use a
Toffee `Scoreboard` so mismatches produce structured, pytest-native
diagnostics.
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from toffee import Scoreboard

from .transactions import (
    ACQUIRE_BLOCK_OPCODE,
    ACQUIRE_PERM_OPCODE,
    SOURCE_AMO,
    SOURCE_LOAD,
    SOURCE_STORE,
    GrantBeat,
    MainPipeResponse,
    QueryAccept,
    QueryRequest,
    S2Info,
    S3Info,
    TransactionValidationError,
)


class CheckerError(AssertionError):
    """Semantic contract violation observed by the protocol checker."""


@dataclass(frozen=True)
class AcquireEvent:
    channel: int
    opcode: int
    param: int
    size: int
    source: int
    address: int
    user_alias: int
    user_vaddr: int
    user_req_source: int
    user_need_hint: int
    tick: int
    kind_code: int
    request: QueryRequest | None

    def as_dict(self) -> dict[str, int]:
        return {
            "channel": self.channel,
            "opcode": self.opcode,
            "param": self.param,
            "size": self.size,
            "source": self.source,
            "address": self.address,
            "user_alias": self.user_alias,
            "user_vaddr": self.user_vaddr,
            "user_req_source": self.user_req_source,
            "user_need_hint": self.user_need_hint,
        }


@dataclass(frozen=True)
class FinishEvent:
    channel: int
    sink: int
    tick: int


@dataclass(frozen=True)
class InstallEvent:
    snapshot: Mapping[str, int]
    tick: int


@dataclass(frozen=True)
class RefillEvent:
    s2_miss_id: int | None
    snapshot: Mapping[str, int]
    tick: int


class ProtocolChecker:
    """Contract-level checker plus per-identity obligation tracking."""

    _ACQUIRE_REQUIRED = (
        "valid",
        "opcode",
        "param",
        "size",
        "source",
        "address",
        "user_alias",
        "user_vaddr",
        "user_req_source",
        "user_need_hint",
    )
    _FINISH_REQUIRED = ("valid", "ready", "sink")
    _INSTALL_REQUIRED = (
        "valid",
        "miss_id",
        "occupy_way",
        "miss_fail_cause_evict_btot",
        "source",
        "cmd",
        "vaddr",
        "addr",
        "word_idx",
        "amo_data",
        "amo_mask",
        "amo_cmp",
        "pf_source",
        "access",
        "request_id",
    )
    _REFILL_REQUIRED = (
        "valid",
        "store_data",
        "store_mask",
        "miss_param",
        "error_denied",
        "error_corrupt",
        "refill_latency",
    )
    _GRANT_KEYS = (
        "opcode",
        "param",
        "size",
        "source",
        "sink",
        "denied",
        "data",
        "corrupt",
    )

    def __init__(self) -> None:
        self.boards: dict[str, Scoreboard[Any, Any]] = {
            "query_payload": Scoreboard("checker.query_payload"),
            "grant_observation": Scoreboard("checker.grant_observation"),
            "refill_error": Scoreboard("checker.refill_error"),
            "install_fields": Scoreboard("checker.install_fields"),
        }
        self._next_uid = 0
        self.offers: dict[int, QueryRequest] = {}
        self.pending_accept: dict[int, QueryRequest] = {}
        self.awaiting_monitor: dict[int, QueryRequest] = {}
        self.accepted: dict[int, QueryAccept] = {}
        self.rejected: dict[int, str] = {}

        self.acquires: list[AcquireEvent] = []
        self.grants: list[tuple[int, GrantBeat, int]] = []
        self.finishes: list[FinishEvent] = []
        self.installs: list[InstallEvent] = []
        self.refills: list[RefillEvent] = []
        self.s2_probes: list[S2Info] = []
        self.s3_probes: list[S3Info] = []

        self._active_sources: set[int] = set()
        self._entry_occupy_way: dict[int, int] = {}
        self._entry_evict_btot: dict[int, int] = {}
        self._grants_by_sink: dict[tuple[int, int], GrantBeat] = {}
        self._finished_sinks: set[tuple[int, int]] = set()
        self._grant_errors: dict[int, tuple[int, int]] = defaultdict(lambda: (0, 0))
        self._pending_grants: dict[int, deque[GrantBeat]] = {
            0: deque(),
            1: deque(),
        }
        self._expected_refills: set[int] = set()
        self.event_count = 0
        self.open_gaps: list[str] = [
            "port 0 io_resp_0/handled/merged are not exported (OBS-RESP0/OBS-MERGED)",
            "refill_info store_data byte-merge is checked by the reference model stage",
        ]

    # ------------------------------------------------------------------
    # Query request / response accounting.
    # ------------------------------------------------------------------
    def new_offer(self, request: QueryRequest) -> int:
        uid = self._next_uid
        self._next_uid += 1
        self.offers[uid] = request
        self.pending_accept[uid] = request
        self.event_count += 1
        return uid

    def note_driver_accept(self, uid: int) -> None:
        if uid not in self.offers:
            raise CheckerError(f"driver reported acceptance for unknown uid {uid}")
        if uid in self.accepted:
            raise CheckerError(f"duplicate driver acceptance for uid {uid}")
        if uid in self.rejected:
            raise CheckerError(f"driver acceptance after rejected uid {uid}: {self.rejected[uid]}")
        self.awaiting_monitor[uid] = self.offers[uid]

    def record_reject(self, uid: int, reason: str) -> None:
        if uid not in self.offers:
            raise CheckerError(f"reject recorded for unknown uid {uid}")
        if uid in self.accepted:
            raise CheckerError(f"reject recorded after acceptance for uid {uid}")
        self.pending_accept.pop(uid, None)
        self.awaiting_monitor.pop(uid, None)
        self.rejected[uid] = reason
        self.event_count += 1

    def record_accept(
        self,
        uid: int,
        snapshot: Mapping[str, int],
        *,
        tick: int,
    ) -> QueryAccept:
        if uid not in self.offers:
            raise CheckerError(f"unattributed acceptance response for unknown uid {uid}")
        if uid in self.accepted:
            raise CheckerError(f"duplicate acceptance response for uid {uid}")
        if uid in self.rejected:
            raise CheckerError(f"acceptance response for rejected uid {uid}: {self.rejected[uid]}")
        request = self.offers[uid]
        port = request.port
        expected = {k: v for k, v in request.bundle_values().items() if k != "valid"}
        missing = sorted(set(expected) - set(snapshot))
        if missing:
            raise CheckerError(
                f"query port {port} acceptance snapshot missing payload fields: {missing}"
            )
        actual = {name: int(snapshot[name]) for name in expected}
        self.boards["query_payload"].check(expected=expected, actual=actual)

        if port == 0:
            resp_id = None
            resp_handled = None
        else:
            for key in ("resp_id", "resp_handled"):
                if key not in snapshot:
                    raise CheckerError(
                        f"query port {port} acceptance snapshot missing response field {key!r}"
                    )
            resp_id = int(snapshot["resp_id"])
            resp_handled = int(snapshot["resp_handled"])
            if not 0 <= resp_id <= 15:
                raise CheckerError(f"query port {port} accepted resp_id={resp_id} out of 0..15")
            if resp_handled != 1:
                raise CheckerError(
                    f"query port {port} accepted snapshot resp_handled={resp_handled}, "
                    "expected 1 on the fire edge (ready and handled are same-cycle)"
                )
        accept = QueryAccept(
            uid=uid,
            request=request,
            ready=1,
            resp_id=resp_id,
            resp_handled=resp_handled,
            tick=tick,
            snapshot=MappingProxyType(dict(snapshot)),
        )
        self.pending_accept.pop(uid, None)
        self.awaiting_monitor.pop(uid, None)
        self.accepted[uid] = accept
        self.event_count += 1
        return accept

    # ------------------------------------------------------------------
    # Acquire / channel / allocation checks.
    # ------------------------------------------------------------------
    def _match_request(self, address: int, user_vaddr: int, user_alias: int) -> QueryRequest | None:
        candidates = [
            accept.request
            for accept in self.accepted.values()
            if accept.request.addr == address
            and (accept.request.vaddr >> 6) == user_vaddr
            and accept.request.vaddr_alias == user_alias
        ]
        if not candidates:
            return None
        # Same-block merge followers share fields; prefer the earliest owner.
        return candidates[0]

    def record_acquire(
        self,
        channel: int,
        snapshot: Mapping[str, int],
        *,
        tick: int,
    ) -> AcquireEvent:
        missing = sorted(set(self._ACQUIRE_REQUIRED) - set(snapshot))
        if missing:
            raise CheckerError(f"acquire channel {channel} snapshot missing fields: {missing}")
        if channel not in (0, 1):
            raise CheckerError(f"acquire channel must be 0 or 1, got {channel}")
        opcode = int(snapshot["opcode"])
        param = int(snapshot["param"])
        size = int(snapshot["size"])
        source = int(snapshot["source"])
        address = int(snapshot["address"])
        user_alias = int(snapshot["user_alias"])
        user_vaddr = int(snapshot["user_vaddr"])
        user_req_source = int(snapshot["user_req_source"])
        user_need_hint = int(snapshot["user_need_hint"])

        width_checks = {
            "opcode": (opcode, 4),
            "param": (param, 3),
            "size": (size, 3),
            "source": (source, 6),
            "address": (address, 48),
            "user_alias": (user_alias, 2),
            "user_vaddr": (user_vaddr, 44),
            "user_req_source": (user_req_source, 5),
            "user_need_hint": (user_need_hint, 1),
        }
        for name, (value, width) in width_checks.items():
            if not 0 <= value < (1 << width):
                raise CheckerError(
                    f"acquire channel {channel} {name}={value} does not fit in {width} bits"
                )

        if not (0 <= source <= 15 or source == 17):
            raise CheckerError(f"acquire source={source} is outside MSHR ids 0..15 (or CMO 17)")
        expected_channel = (address >> 6) & 1
        if channel != expected_channel:
            raise CheckerError(
                f"acquire channel mismatch: address=0x{address:x} selects channel "
                f"{expected_channel}, observed on channel {channel}"
            )
        if size != 6:
            raise CheckerError(f"acquire size={size}, expected 6 (64B line)")
        if source == 17:
            if opcode not in (12, 13, 14):
                raise CheckerError(
                    f"CMO acquire opcode={opcode} is not CBO clean/flush/inval (12/13/14)"
                )
        elif opcode not in (ACQUIRE_BLOCK_OPCODE, ACQUIRE_PERM_OPCODE):
            raise CheckerError(
                f"acquire opcode={opcode} is not AcquireBlock(6)/AcquirePerm(7)"
            )

        request = None
        kind_code = 0
        if source != 17:
            request = self._match_request(address, user_vaddr, user_alias)
            if request is None:
                raise CheckerError(
                    "unattributed acquire: no accepted request matches "
                    f"address=0x{address:x}, user_vaddr=0x{user_vaddr:x}, alias={user_alias}"
                )
            if request.source == SOURCE_LOAD:
                expected_opcode = ACQUIRE_BLOCK_OPCODE
                kind_code = 0
            elif request.source == SOURCE_STORE:
                expected_opcode = (
                    ACQUIRE_PERM_OPCODE if request.full_overwrite else ACQUIRE_BLOCK_OPCODE
                )
                kind_code = 2 if request.full_overwrite else 1
            elif request.source == SOURCE_AMO:
                expected_opcode = None
                kind_code = 3
            else:
                expected_opcode = None
                kind_code = 0
            if expected_opcode is not None and opcode != expected_opcode:
                raise CheckerError(
                    f"acquire opcode mismatch for source={request.source}: "
                    f"expected {expected_opcode}, observed {opcode}"
                )
            if source in self._active_sources:
                raise CheckerError(
                    f"duplicate Acquire for source id {source} before release/ack"
                )
            self._active_sources.add(source)
            self._entry_occupy_way[source] = request.occupy_way
            self._entry_evict_btot[source] = 0

        event = AcquireEvent(
            channel=channel,
            opcode=opcode,
            param=param,
            size=size,
            source=source,
            address=address,
            user_alias=user_alias,
            user_vaddr=user_vaddr,
            user_req_source=user_req_source,
            user_need_hint=user_need_hint,
            tick=tick,
            kind_code=kind_code,
            request=request,
        )
        self.acquires.append(event)
        self.event_count += 1
        return event

    def note_release(self, source: int) -> None:
        """Independent model/release proof may retire a source id for reuse."""
        self._active_sources.discard(source)

    # ------------------------------------------------------------------
    # Grant / install / refill_info / finish matching.
    # ------------------------------------------------------------------
    def note_grant_sent(self, channel: int, beat: GrantBeat) -> None:
        if channel != beat.channel:
            raise CheckerError(
                f"grant channel {channel} does not match beat channel {beat.channel}"
            )
        self._pending_grants[channel].append(beat)

    def cancel_last_grant(self, channel: int) -> None:
        if self._pending_grants[channel]:
            self._pending_grants[channel].pop()

    def record_grant(
        self,
        channel: int,
        snapshot: Mapping[str, int],
        *,
        tick: int,
    ) -> GrantBeat:
        if not self._pending_grants[channel]:
            raise CheckerError(
                f"unexpected or duplicate Grant observation on channel {channel}"
            )
        beat = self._pending_grants[channel].popleft()
        missing = sorted(set(self._GRANT_KEYS) - set(snapshot))
        if missing:
            raise CheckerError(f"grant channel {channel} observation missing fields: {missing}")
        expected = {k: getattr(beat, k) for k in self._GRANT_KEYS}
        actual = {k: int(snapshot[k]) for k in self._GRANT_KEYS}
        self.boards["grant_observation"].check(expected=expected, actual=actual)

        self.grants.append((channel, beat, tick))
        self._grants_by_sink[(channel, beat.sink)] = beat
        old_denied, old_corrupt = self._grant_errors[beat.source]
        self._grant_errors[beat.source] = (
            old_denied | beat.denied,
            old_corrupt | beat.corrupt,
        )
        self.event_count += 1
        return beat

    def note_s2_probe(self, info: S2Info) -> None:
        self.s2_probes.append(info)
        # Independent BtoT way model: s2 evict switches the entry occupy_way to
        # next_evict_way and marks miss_fail_cause_evict_btot; replay clears the
        # evict marker without restoring the already-updated way.
        if info.miss_id in self._entry_occupy_way:
            if info.replay_to_mq:
                self._entry_evict_btot[info.miss_id] = 0
            elif info.evict_btot_way:
                self._entry_occupy_way[info.miss_id] = info.next_evict_way
                self._entry_evict_btot[info.miss_id] = 1
        self.event_count += 1

    def note_s3_probe(self, info: S3Info) -> None:
        self.s3_probes.append(info)
        if info.replay_to_mq and info.miss_id in self._entry_evict_btot:
            self._entry_evict_btot[info.miss_id] = 0
        self.event_count += 1

    def record_refill_info(
        self,
        s2_miss_id: int | None,
        snapshot: Mapping[str, int],
        *,
        tick: int,
    ) -> RefillEvent:
        missing = sorted(set(self._REFILL_REQUIRED) - set(snapshot))
        if missing:
            raise CheckerError(f"refill_info snapshot missing fields: {missing}")
        if int(snapshot["valid"]) != 1:
            raise CheckerError("refill_info monitor delivered a snapshot with valid=0")
        if s2_miss_id is None:
            raise CheckerError("refill_info observed without an active MainPipe s2 probe")
        if int(snapshot["store_mask"]) != (1 << 64) - 1:
            raise CheckerError(
                f"refill_info store_mask=0x{int(snapshot['store_mask']):x}, expected 64-bit all ones"
            )
        if int(snapshot["refill_latency"]) != 0:
            raise CheckerError(
                f"refill_info refill_latency={int(snapshot['refill_latency'])}, expected 0 for non-prefetch source"
            )
        expected_denied, expected_corrupt = self._grant_errors[s2_miss_id]
        actual = {
            "error_denied": int(snapshot["error_denied"]),
            "error_corrupt": int(snapshot["error_corrupt"]),
        }
        self.boards["refill_error"].check(
            expected={"error_denied": expected_denied, "error_corrupt": expected_corrupt},
            actual=actual,
        )
        event = RefillEvent(
            s2_miss_id=s2_miss_id,
            snapshot=MappingProxyType(dict(snapshot)),
            tick=tick,
        )
        self.refills.append(event)
        self._expected_refills.discard(s2_miss_id)
        self.event_count += 1
        return event

    def expect_refill_info(self, miss_id: int) -> None:
        self._expected_refills.add(miss_id)

    def record_install(self, snapshot: Mapping[str, int], *, tick: int) -> InstallEvent:
        missing = sorted(set(self._INSTALL_REQUIRED) - set(snapshot))
        if missing:
            raise CheckerError(f"main_pipe_req snapshot missing fields: {missing}")
        miss_id = int(snapshot["miss_id"])
        if not 0 <= miss_id <= 15:
            raise CheckerError(f"main_pipe_req miss_id={miss_id} out of 0..15")
        address = int(snapshot["addr"])
        matches = [
            accept.request
            for accept in self.accepted.values()
            if accept.request.addr == address
            and accept.request.request_id == int(snapshot["request_id"])
        ]
        if not matches:
            raise CheckerError(
                "unattributed main_pipe_req install: no accepted request matches "
                f"addr=0x{address:x}, request_id={int(snapshot['request_id'])}"
            )
        request = matches[0]
        expected = {
            "occupy_way": self._entry_occupy_way.get(miss_id, request.occupy_way),
            "miss_fail_cause_evict_btot": self._entry_evict_btot.get(miss_id, 0),
            "source": request.source,
            "cmd": request.cmd,
            "vaddr": request.vaddr,
            "addr": request.addr,
            "word_idx": request.word_idx,
            "amo_data": request.amo_data,
            "amo_mask": request.amo_mask,
            "amo_cmp": request.amo_cmp,
            "pf_source": request.pf_source,
            "request_id": request.request_id,
            "miss_id": miss_id,
        }
        actual = {name: int(snapshot[name]) for name in expected}
        self.boards["install_fields"].check(expected=expected, actual=actual)
        event = InstallEvent(snapshot=MappingProxyType(dict(snapshot)), tick=tick)
        self.installs.append(event)
        self.event_count += 1
        return event

    def record_finish(
        self,
        channel: int,
        snapshot: Mapping[str, int],
        *,
        tick: int,
    ) -> FinishEvent:
        missing = sorted(set(self._FINISH_REQUIRED) - set(snapshot))
        if missing:
            raise CheckerError(f"finish channel {channel} snapshot missing fields: {missing}")
        sink = int(snapshot["sink"])
        key = (channel, sink)
        if key not in self._grants_by_sink:
            raise CheckerError(
                f"unattributed Finish: no Grant on channel {channel} with sink={sink}"
            )
        if key in self._finished_sinks:
            raise CheckerError(f"duplicate Finish for channel {channel} sink={sink}")
        self._finished_sinks.add(key)
        event = FinishEvent(channel=channel, sink=sink, tick=tick)
        self.finishes.append(event)
        self.event_count += 1
        return event

    # ------------------------------------------------------------------
    # Completion obligations.
    # ------------------------------------------------------------------
    def pending_obligations(self) -> dict[str, list[str]]:
        pending: dict[str, list[str]] = {}
        if self.pending_accept:
            pending["offers_without_acceptance"] = [
                f"uid={uid} port={req.port} addr=0x{req.addr:x}"
                for uid, req in sorted(self.pending_accept.items())
            ]
        if self.awaiting_monitor:
            pending["missing_accept_monitor_response"] = [
                f"uid={uid} port={req.port} addr=0x{req.addr:x}"
                for uid, req in sorted(self.awaiting_monitor.items())
            ]
        missing_grants = {
            channel: len(queue)
            for channel, queue in self._pending_grants.items()
            if queue
        }
        if missing_grants:
            pending["missing_grant_observation"] = [
                f"channel={channel} count={count}"
                for channel, count in sorted(missing_grants.items())
            ]
        if self._expected_refills:
            pending["missing_refill_info"] = [
                f"s2_miss_id={miss_id}" for miss_id in sorted(self._expected_refills)
            ]
        return pending

    def require_clean(self) -> None:
        pending = self.pending_obligations()
        if pending:
            details = "; ".join(
                f"{kind}: {', '.join(items)}" for kind, items in pending.items()
            )
            raise CheckerError(f"unsettled checker obligations: {details}")

    def summary(self) -> dict[str, Any]:
        return {
            "offers": len(self.offers),
            "accepted": len(self.accepted),
            "rejected": len(self.rejected),
            "acquires": len(self.acquires),
            "grants": len(self.grants),
            "installs": len(self.installs),
            "refills": len(self.refills),
            "finishes": len(self.finishes),
            "pending": self.pending_obligations(),
        }
