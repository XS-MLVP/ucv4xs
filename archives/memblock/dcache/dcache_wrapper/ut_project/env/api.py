"""Stable basic transaction API types and channel contracts.

The handle separates four moments of a transaction:

- offered: the request was submitted to the channel driver (valid presented);
- accepted: the valid/ready handshake fired;
- responded: a response was recorded from the channel's unique monitor or
  same-edge snapshot;
- completed: the caller compared the independent expected and closed the
  identity ledger.

An explicitly abandoned request is cancelled with a non-empty reason.  A
handle is never completed automatically and finish() never fabricates a
response or clears outstanding work.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from transactions import (
    minimal_atomic_request,
    minimal_cmo_request,
    minimal_l2_b_request,
    minimal_l2_d_request,
    minimal_load_request,
    minimal_prefetch_request,
    minimal_store_request,
)


@dataclass
class TransactionHandle:
    """One offered transaction and its explicit lifecycle state."""

    uid: int
    channel: str
    request: Any
    state: str = "offered"
    offered: bool = True
    accepted: bool = False
    responded: bool = False
    completed: bool = False
    cancelled: bool = False
    acceptance_event: Any = None
    response: Any = None
    response_monitor: str | None = None
    cancel_reason: str | None = None

    @property
    def outstanding(self) -> bool:
        return not (self.completed or self.cancelled)

    def mark_accepted(self, event: Any) -> None:
        if self.cancelled:
            raise AssertionError(
                f"{self.channel} uid={self.uid}: cannot accept cancelled transaction"
            )
        if self.accepted:
            raise AssertionError(
                f"{self.channel} uid={self.uid}: accepted more than once"
            )
        self.accepted = True
        self.acceptance_event = event
        self.state = "accepted"

    def mark_responded(self, event: Any, monitor: str | None = None) -> None:
        if not self.accepted:
            raise AssertionError(
                f"{self.channel} uid={self.uid}: response before acceptance"
            )
        if self.completed or self.cancelled:
            raise AssertionError(
                f"{self.channel} uid={self.uid}: response after terminal state {self.state}"
            )
        if self.responded:
            raise AssertionError(
                f"{self.channel} uid={self.uid}: response recorded more than once"
            )
        self.responded = True
        self.response = event
        self.response_monitor = monitor
        self.state = "responded"

    def mark_completed(self) -> None:
        if not self.accepted:
            raise AssertionError(
                f"{self.channel} uid={self.uid}: cannot complete before acceptance"
            )
        if self.cancelled:
            raise AssertionError(
                f"{self.channel} uid={self.uid}: cannot complete cancelled transaction"
            )
        if self.completed:
            raise AssertionError(
                f"{self.channel} uid={self.uid}: completed more than once"
            )
        self.completed = True
        self.state = "completed"

    def mark_cancelled(self, reason: str) -> None:
        if not reason:
            raise ValueError("cancel reason must be non-empty")
        if self.completed:
            raise AssertionError(
                f"{self.channel} uid={self.uid}: cannot cancel completed transaction"
            )
        if self.cancelled:
            raise AssertionError(
                f"{self.channel} uid={self.uid}: cancelled more than once"
            )
        self.cancelled = True
        self.cancel_reason = reason
        self.state = "cancelled"


@dataclass(frozen=True)
class ChannelContract:
    """Minimal legal transaction and terminal contract for one API channel."""

    channel: str
    request_type: str
    response_kind: str
    response_monitor: str | None
    response_required: bool
    minimal_legal: str
    independent_expected: str
    open_issues: tuple[str, ...] = ()
    minimal_builder: Callable[..., Any] | None = None


CHANNEL_CONTRACTS: dict[str, ChannelContract] = {
    "load_0": ChannelContract(
        "load_0",
        "LoadRequest",
        "snapshot_open",
        None,
        True,
        "minimal_load_request(lane=0): cmd=0, vaddr=0x1000, vaddr_dup=0x1000, mask=0xFF, instrtype=0, lqIdx=0, is128Req=0, s1_kill=0, s2_kill=0, dup=0",
        "request accepted exactly once on req valid&&ready; response bits are observed by same-edge snapshot, but load resp has no valid/ready ports",
        (
            "load response valid/phase/count contract is open; do not invent a response handshake",
            "s1_kill/s2_kill and load response field semantics await owner confirmation",
        ),
        lambda **kw: minimal_load_request(lane=0, **kw),
    ),
    "load_1": ChannelContract(
        "load_1",
        "LoadRequest",
        "snapshot_open",
        None,
        True,
        "minimal_load_request(lane=1): same fields with lane=1",
        "request accepted exactly once on req valid&&ready; response bits are observed by same-edge snapshot, but load resp has no valid/ready ports",
        (
            "load response valid/phase/count contract is open; do not invent a response handshake",
            "s1_kill/s2_kill and load response field semantics await owner confirmation",
        ),
        lambda **kw: minimal_load_request(lane=1, **kw),
    ),
    "load_2": ChannelContract(
        "load_2",
        "LoadRequest",
        "snapshot_open",
        None,
        True,
        "minimal_load_request(lane=2): same fields with lane=2",
        "request accepted exactly once on req valid&&ready; response bits are observed by same-edge snapshot, but load resp has no valid/ready ports",
        (
            "load response valid/phase/count contract is open; do not invent a response handshake",
            "s1_kill/s2_kill and load response field semantics await owner confirmation",
        ),
        lambda **kw: minimal_load_request(lane=2, **kw),
    ),
    "store": ChannelContract(
        "store",
        "StoreRequest",
        "valid_only",
        None,
        True,
        "minimal_store_request(): vaddr=0x1000, addr=0x1000, data=0, mask=0x1, id=1",
        "request accepted exactly once on req valid&&ready; hit_resp or replay_resp valid-only event carries bits_id == request.id exactly once; final bytes follow independent line model",
        (
            "hit_resp/replay_resp have no ready signal; use valid-only event monitors",
            "store error result domain and writeback blocking details await owner confirmation",
        ),
        minimal_store_request,
    ),
    "atomics": ChannelContract(
        "atomics",
        "AtomicRequest",
        "valid_only",
        "atomics_resp_monitor",
        True,
        "minimal_atomic_request(): cmd=0, vaddr=0x1000, addr=0x1000, word_idx=0, amo_data=0, amo_mask=0x1, amo_cmp=0",
        "request accepted exactly once on req valid&&ready; resp_valid event occurs exactly once and non-error flags are 0; the request has no id port, so resp bits_id origin/encoding is open and not compared to a request id; data follows independent AMO model",
        (
            "atomics resp is valid-only (no ready); block_lr has no ready handshake",
            "AMO cmd/mask arithmetic model and block_lr semantics await confirmation",
        ),
        minimal_atomic_request,
    ),
    "cmo_req": ChannelContract(
        "cmo_req",
        "CmoRequest",
        "ready_valid",
        "cmo_resp_monitor",
        True,
        "minimal_cmo_request(): opcode=0, address=0x1000",
        "request accepted exactly once on req valid&&ready; exactly one resp valid&&ready handshake; denied/corrupt reflect injected L2 error (no error -> 0/0)",
        (
            "opcode encoding and response encoding await owner confirmation",
            "CMO request requires legal L2 A/C peer response to complete",
        ),
        minimal_cmo_request,
    ),
    "prefetch": ChannelContract(
        "prefetch",
        "PrefetchRequest",
        "none",
        None,
        False,
        "minimal_prefetch_request(): paddr=0x1000, vaddr=0x1000, pf_source_value=0",
        "request accepted exactly once on req valid&&ready; no response obligation; wrapper must not fabricate a handshake",
        (
            "prefetch filtering/priority and A/D side effects await owner confirmation",
            "request payload is driven but not echoed by a dedicated response monitor",
        ),
        minimal_prefetch_request,
    ),
    "l2_ch0_b": ChannelContract(
        "l2_ch0_b",
        "L2BRequest",
        "ready_valid",
        None,
        True,
        "minimal_l2_b_request(): param=0, address=0x1000, data=0",
        "B probe accepted exactly once on b valid&&ready; C ProbeAck handshake exactly once per probe; E sink belongs to refill grantack finish, not probe",
        (
            "probe lifecycle and C field semantics await owner confirmation",
            "probe response is C ProbeAck only; E finish belongs to refill grantack",
        ),
        minimal_l2_b_request,
    ),
    "l2_ch1_b": ChannelContract(
        "l2_ch1_b",
        "L2BRequest",
        "ready_valid",
        None,
        True,
        "minimal_l2_b_request(): same fields on channel 1",
        "B probe accepted exactly once on b valid&&ready; C ProbeAck handshake exactly once per probe; E sink belongs to refill grantack finish, not probe",
        (
            "probe lifecycle and C field semantics await owner confirmation",
            "probe response is C ProbeAck only; E finish belongs to refill grantack",
        ),
        minimal_l2_b_request,
    ),
    "l2_ch0_d": ChannelContract(
        "l2_ch0_d",
        "L2DRequest",
        "none",
        None,
        False,
        "minimal_l2_d_request(): opcode=0, param=0, size=5, source=0, sink=0, denied=0, echo_isKeyword=0, data=0, corrupt=0",
        "D is a legal response only after an observed A Acquire on the same channel with matching source/sink/address; send accepted exactly once on d valid&&ready",
        (
            "standalone D without a preceding A Acquire is out-of-protocol and not legal stimulus",
            "opcode/size/param encodings await owner confirmation",
        ),
        minimal_l2_d_request,
    ),
    "l2_ch1_d": ChannelContract(
        "l2_ch1_d",
        "L2DRequest",
        "none",
        None,
        False,
        "minimal_l2_d_request(): same fields on channel 1",
        "D is a legal response only after an observed A Acquire on the same channel with matching source/sink/address; send accepted exactly once on d valid&&ready",
        (
            "standalone D without a preceding A Acquire is out-of-protocol and not legal stimulus",
            "opcode/size/param encodings await owner confirmation",
        ),
        minimal_l2_d_request,
    ),
}


def contract_for(channel: str) -> ChannelContract:
    try:
        return CHANNEL_CONTRACTS[channel]
    except KeyError:
        raise KeyError(f"unknown transaction channel {channel!r}") from None


MINIMAL_TRANSACTIONS = {
    channel: contract.minimal_builder
    for channel, contract in CHANNEL_CONTRACTS.items()
    if contract.minimal_builder is not None
}


def assert_id_echo(expected_id: int, actual_id: int, context: str) -> None:
    """Independent identity check: response id must echo the accepted request id."""
    if expected_id != actual_id:
        raise AssertionError(
            f"{context}: response id {actual_id} does not echo request id {expected_id}"
        )


__all__ = [
    "CHANNEL_CONTRACTS",
    "ChannelContract",
    "MINIMAL_TRANSACTIONS",
    "TransactionHandle",
    "assert_id_echo",
    "contract_for",
]
