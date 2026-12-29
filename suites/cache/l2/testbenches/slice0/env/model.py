"""Bookkeeping and candidate reference behavior for Slice requests."""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import Any, Mapping


class SliceModelError(RuntimeError):
    """Base class for violations found by the Slice transaction ledger."""


@dataclass(frozen=True)
class OracleBasis:
    """Machine-readable scope of the input-history property oracle."""

    basis: str
    source: str
    configuration: str
    identity: str
    units: str
    granularity: str
    temporal: str
    verified_properties: tuple[str, ...]
    open_semantics: tuple[str, ...]


ORACLE_BASIS = OracleBasis(
    basis="inferred",
    source=(
        "accepted-input history and staged Slice port declarations; "
        "no external protocol or microarchitecture contract"
    ),
    configuration=(
        "runtime_options.ut_reference_model enabled; top-level Slice; "
        "one clock; D and fromL2pft completion properties"
    ),
    identity=(
        "environment-local UID obligation plus accepted request source; "
        "D responses are correlated by the sampled 8-bit bits_source"
    ),
    units=(
        "source is the raw port integer; tick is the monitor's integer "
        "clock-edge index, not wall time or an architecture latency unit"
    ),
    granularity=(
        "one accepted transaction at a time; named-field equality and "
        "full declared port-width comparison"
    ),
    temporal=(
        "offer precedes valid&&ready acceptance; completion cannot precede "
        "acceptance; no fixed latency or external response ordering claim"
    ),
    verified_properties=(
        "offered, accepted, completed, cancelled, and outstanding are distinct",
        "one source-identified completion consumes one accepted D obligation",
        "unmatched, duplicate, wrong-source, and backward-time completions fail",
        "closure requires every offered obligation to be accepted or cancelled",
        "response completions and input-side RX beats are accounted separately",
        "D valid and source match the accepted input; all named port widths remain declared widths",
    ),
    open_semantics=(
        "D opcode, param, sink, echo, data, denied, and corrupt values",
        "prefetch/B/E/CHI payload semantics and exact completion latency",
        "candidate response routing and same-source correlation order",
        "reset cancellation, refill, coherence, and internal cache state",
    ),
)


class UnexpectedAcceptanceError(SliceModelError):
    """A DUT handshake had no matching request offered by the environment."""


class UnexpectedResponseError(SliceModelError):
    """A response did not match any accepted outstanding obligation."""


class ResetBoundaryError(SliceModelError):
    """An idle-only reset was attempted while obligations existed."""


class TemporalOrderError(SliceModelError):
    """Acceptance or completion was observed before its causal predecessor."""


class LedgerNotClosedError(SliceModelError):
    """A bounded observation window ended with outstanding obligations."""


@dataclass(frozen=True)
class ARequest:
    uid: str | None = None
    opcode: int = 4
    param: int = 0
    size: int = 5
    source: int = 1
    address: int = 0
    user_reqSource: int = 0
    user_alias: int = 0
    user_vaddr: int = 0
    user_needHint: int = 0
    corrupt: int = 0
    echo_isKeyword: int = 0

    def payload(self) -> dict[str, int]:
        return {
            "bits_opcode": self.opcode,
            "bits_param": self.param,
            "bits_size": self.size,
            "bits_source": self.source,
            "bits_address": self.address,
            "bits_user_reqSource": self.user_reqSource,
            "bits_user_alias": self.user_alias,
            "bits_user_vaddr": self.user_vaddr,
            "bits_user_needHint": self.user_needHint,
            "bits_echo_isKeyword": self.echo_isKeyword,
            "bits_corrupt": self.corrupt,
        }


@dataclass(frozen=True)
class CRequest:
    uid: str | None = None
    opcode: int = 0
    param: int = 0
    size: int = 5
    source: int = 1
    address: int = 0
    data: int = 0
    corrupt: int = 0

    def payload(self) -> dict[str, int]:
        return {
            "bits_opcode": self.opcode,
            "bits_param": self.param,
            "bits_size": self.size,
            "bits_source": self.source,
            "bits_address": self.address,
            "bits_data": self.data,
            "bits_corrupt": self.corrupt,
        }


@dataclass(frozen=True)
class PrefetchRequest:
    uid: str | None = None
    tag: int = 0
    set: int = 0
    vaddr: int = 0
    needT: int = 0
    source: int = 1
    pfSource: int = 0
    cdpPfDepth: int = 0

    def payload(self) -> dict[str, int]:
        return {
            "bits_tag": self.tag,
            "bits_set": self.set,
            "bits_vaddr": self.vaddr,
            "bits_needT": self.needT,
            "bits_source": self.source,
            "bits_pfSource": self.pfSource,
            "bits_cdpPfDepth": self.cdpPfDepth,
        }


@dataclass(frozen=True)
class RxSnpRequest:
    uid: str | None = None
    qos: int = 0
    srcID: int = 0
    txnID: int = 0
    fwdNID: int = 0
    fwdTxnID: int = 0
    opcode: int = 0
    addr: int = 0
    ns: int = 0
    doNotGoToSD: int = 0
    retToSrc: int = 0
    traceTag: int = 0
    mpam_perfMonGroup: int = 0
    mpam_partID: int = 0
    mpam_mpamNS: int = 0

    def payload(self) -> dict[str, int]:
        return {
            "bits_qos": self.qos,
            "bits_srcID": self.srcID,
            "bits_txnID": self.txnID,
            "bits_fwdNID": self.fwdNID,
            "bits_fwdTxnID": self.fwdTxnID,
            "bits_opcode": self.opcode,
            "bits_addr": self.addr,
            "bits_ns": self.ns,
            "bits_doNotGoToSD": self.doNotGoToSD,
            "bits_retToSrc": self.retToSrc,
            "bits_traceTag": self.traceTag,
            "bits_mpam_perfMonGroup": self.mpam_perfMonGroup,
            "bits_mpam_partID": self.mpam_partID,
            "bits_mpam_mpamNS": self.mpam_mpamNS,
        }


@dataclass(frozen=True)
class RequestRecord:
    uid: str
    channel: str
    route: str
    source: int | None
    fields: Mapping[str, int]
    offered_tick: int | None = None
    accepted_tick: int | None = None
    completed_tick: int | None = None
    completion: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class DResponse:
    tick: int
    source: int
    sink: int
    opcode: int
    param: int
    denied: int
    corrupt: int


@dataclass(frozen=True)
class LedgerStatus:
    offered: int
    accepted: int
    completed: int
    cancelled: int
    outstanding: int
    unaccepted: int
    responses: int
    probes: int
    unmatched_ack: int
    rx_events: int

    @property
    def closed(self) -> bool:
        return self.outstanding == 0 and self.unaccepted == 0


class SliceReferenceModel:
    """Independent input-history property oracle for observable Slice completions.

    Correctness properties are built only from caller-observed offers,
    ``valid && ready`` acceptances, and immutable monitor snapshots.  The model
    never reads a DUT instance or DUT internal state.  Its default channel
    routing is an explicitly inferred correlation hint from the staged design
    specification, not a confirmed protocol rule.  Completion fields whose
    meaning remains OPEN are recorded for diagnosis but are never turned into
    expected values.  ``tick`` is the monitor's integer clock-edge index.
    """

    def __init__(self) -> None:
        self._sequence: dict[str, int] = defaultdict(int)
        self._offered: dict[str, RequestRecord] = {}
        self._pending: dict[str, deque[str]] = defaultdict(deque)
        self._outstanding: dict[str, RequestRecord] = {}
        self._by_source: dict[int, deque[str]] = defaultdict(deque)
        self._by_route: dict[str, deque[str]] = defaultdict(deque)
        self._completion_order: list[str] = []
        self._grant_sinks: deque[int] = deque()
        self._cancelled: set[str] = set()
        self._responses = 0
        self._rx_events = 0
        self._probes = 0
        self._unmatched_ack = 0

    def clear(self) -> None:
        """Discard per-test bookkeeping without fabricating any completion."""
        self._sequence.clear()
        self._offered.clear()
        self._pending.clear()
        self._outstanding.clear()
        self._by_source.clear()
        self._by_route.clear()
        self._completion_order.clear()
        self._grant_sinks.clear()
        self._cancelled.clear()
        self._responses = 0
        self._rx_events = 0
        self._probes = 0
        self._unmatched_ack = 0

    @property
    def offered(self) -> Mapping[str, RequestRecord]:
        return MappingProxyType(self._offered)

    @property
    def outstanding(self) -> Mapping[str, RequestRecord]:
        return MappingProxyType(self._outstanding)

    @property
    def completion_order(self) -> tuple[str, ...]:
        return tuple(self._completion_order)

    def offer(
        self,
        channel: str,
        request: Any,
        *,
        tick: int | None = None,
        route: str | None = None,
        uid: str | None = None,
    ) -> str:
        if tick is not None and (type(tick) is not int or tick < 0):
            raise ValueError("tick must be a non-negative integer or None")
        fields = dict(request.payload())
        if not fields:
            raise ValueError("request payload must contain at least one field")
        for name, value in fields.items():
            if type(value) is not int or value < 0:
                raise ValueError(f"{channel}.{name} must be a non-negative integer")
        if uid is None:
            uid = getattr(request, "uid", None)
        if uid is None:
            index = self._sequence[channel]
            self._sequence[channel] += 1
            uid = f"{channel}-{index}"
        if not isinstance(uid, str) or not uid:
            raise ValueError("uid must be a non-empty string")
        if uid in self._offered:
            raise ValueError(f"duplicate uid {uid!r}")
        if route is None:
            if channel == "prefetch_req":
                route = (
                    "prefetch_resp"
                    if fields.get("bits_pfSource") in (8, 9)
                    else "d"
                )
            else:
                route = "d" if channel in {"a", "c"} else "chip"
        source = fields.get("bits_source", fields.get("bits_srcID"))
        record = RequestRecord(
            uid=uid,
            channel=channel,
            route=route,
            source=source,
            fields=MappingProxyType(fields),
            offered_tick=tick,
        )
        self._offered[uid] = record
        self._pending[channel].append(uid)
        return uid

    def cancel_offer(self, uid: str) -> None:
        record = self._offered.get(uid)
        if record is None:
            raise KeyError(uid)
        if record.accepted_tick is not None:
            raise ValueError(f"accepted request {uid!r} cannot be cancelled")
        self._pending[record.channel].remove(uid)
        self._cancelled.add(uid)

    def accept_next(self, channel: str, tick: int) -> RequestRecord:
        if type(tick) is not int or tick < 0:
            raise ValueError("tick must be a non-negative integer")
        if not self._pending[channel]:
            raise UnexpectedAcceptanceError(
                f"M-ENV-ACCEPT channel={channel} accepted without an offered request at tick={tick}"
            )
        pending_uid = self._pending[channel][0]
        offered = self._offered[pending_uid]
        if offered.offered_tick is not None and tick < offered.offered_tick:
            raise TemporalOrderError(
                "M-ENV-TEMPORAL acceptance precedes offer for "
                f"uid={pending_uid!r}: offer={offered.offered_tick}, accept={tick}"
            )
        uid = self._pending[channel].popleft()
        record = replace(self._offered[uid], accepted_tick=tick)
        self._offered[uid] = record
        self._outstanding[uid] = record
        self._by_route[record.route].append(uid)
        if record.source is not None and record.route == "d":
            self._by_source[record.source].append(uid)
        return record

    def accepted_for(self, uid: str) -> RequestRecord:
        record = self._offered.get(uid)
        if record is None:
            raise KeyError(uid)
        if record.accepted_tick is None:
            raise UnexpectedAcceptanceError(
                f"M-ENV-ACCEPT driver returned for unaccepted request {uid!r}"
            )
        return record

    def observe_b(self, tick: int) -> None:
        # B probes arise from granted probe work whose lifetime is not fully
        # observable at the top-level pins. Count the delivery without
        # inventing a payload or completion rule.
        self._probes += 1

    def observe_d(self, response: DResponse) -> RequestRecord:
        if type(response.tick) is not int or response.tick < 0:
            raise ValueError("tick must be a non-negative integer")
        queue = self._by_source.get(response.source)
        if not queue:
            raise UnexpectedResponseError(
                "M-ENV-D source "
                f"{response.source} has no outstanding request at tick={response.tick}"
            )
        uid = queue[0]
        record = self._offered[uid]
        if (
            record.accepted_tick is not None
            and response.tick < record.accepted_tick
        ):
            raise TemporalOrderError(
                "M-ENV-TEMPORAL D completion precedes acceptance for "
                f"uid={uid!r}: accept={record.accepted_tick}, "
                f"complete={response.tick}"
            )
        queue.popleft()
        record = self._outstanding.pop(uid)
        completed = replace(
            record,
            completed_tick=response.tick,
            completion=MappingProxyType(
                {
                    "kind": "d",
                    "source": response.source,
                    "sink": response.sink,
                    "opcode": response.opcode,
                    "param": response.param,
                    "denied": response.denied,
                    "corrupt": response.corrupt,
                }
            ),
        )
        self._offered[uid] = completed
        self._completion_order.append(uid)
        self._responses += 1
        self._grant_sinks.append(response.sink & 0xF)
        return completed

    def observe_prefetch_resp(self, tick: int) -> RequestRecord:
        if type(tick) is not int or tick < 0:
            raise ValueError("tick must be a non-negative integer")
        queue = self._by_route.get("prefetch_resp")
        if not queue:
            raise UnexpectedResponseError(
                f"M-ENV-PFRESP without an outstanding fromL2pft request at tick={tick}"
            )
        uid = queue[0]
        record = self._offered[uid]
        if record.accepted_tick is not None and tick < record.accepted_tick:
            raise TemporalOrderError(
                "M-ENV-TEMPORAL prefetch completion precedes acceptance for "
                f"uid={uid!r}: accept={record.accepted_tick}, complete={tick}"
            )
        queue.popleft()
        record = self._outstanding.pop(uid)
        completed = replace(
            record,
            completed_tick=tick,
            completion=MappingProxyType({"kind": "prefetch_resp"}),
        )
        self._offered[uid] = completed
        self._completion_order.append(uid)
        self._responses += 1
        return completed

    def observe_e_ack(self, sink: int) -> bool:
        low_sink = sink & 0xF
        if low_sink not in self._grant_sinks:
            self._unmatched_ack += 1
            return False
        self._grant_sinks.remove(low_sink)
        return True

    def observe_rx(self, kind: str, tick: int) -> None:
        if kind not in {"rxsnp", "rxrsp", "rxdat"}:
            raise ValueError(f"unknown RX kind {kind!r}")
        # These are input-side CHI beats, not completions of offered L1/D
        # requests.  Keep them visible without conflating the two ledgers.
        self._rx_events += 1

    def idle_reset(self, tick: int) -> None:
        pending = sum(len(queue) for queue in self._pending.values())
        if pending or self._outstanding:
            raise ResetBoundaryError(
                "M-ENV-RESET idle reset requested with "
                f"pending={pending}, outstanding={len(self._outstanding)} at tick={tick}"
            )

    def status(self) -> LedgerStatus:
        unaccepted = sum(len(queue) for queue in self._pending.values())
        return LedgerStatus(
            offered=len(self._offered),
            accepted=sum(
                1 for item in self._offered.values() if item.accepted_tick is not None
            ),
            completed=len(self._completion_order),
            cancelled=len(self._cancelled),
            outstanding=len(self._outstanding),
            unaccepted=unaccepted,
            responses=self._responses,
            probes=self._probes,
            unmatched_ack=self._unmatched_ack,
            rx_events=self._rx_events,
        )

    def require_closed(self) -> LedgerStatus:
        status = self.status()
        if not status.closed:
            missing = tuple(self._outstanding)
            raise LedgerNotClosedError(
                f"M-ENV-LEDGER outstanding={status.outstanding} "
                f"unaccepted={status.unaccepted} uids={missing}"
            )
        return status


__all__ = [
    "ARequest",
    "CRequest",
    "DResponse",
    "LedgerNotClosedError",
    "LedgerStatus",
    "ORACLE_BASIS",
    "OracleBasis",
    "PrefetchRequest",
    "RequestRecord",
    "ResetBoundaryError",
    "RxSnpRequest",
    "SliceModelError",
    "SliceReferenceModel",
    "TemporalOrderError",
    "UnexpectedAcceptanceError",
    "UnexpectedResponseError",
]
