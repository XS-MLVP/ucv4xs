"""Reference obligations for the public-292ba8ef6 DefaultConfig leaf.

O1 takes its UID, byte-address, permission and cancellation plans from the
scenario and uses checked rising-edge events for ownership and conservation.
O2 uses the low-48-bit byte address and fixed request vector documented in
the verification spec as implementation characterization. A scenario can
supply an exact expected ID or address. Arbitration, overwrite selection and
parent protocol are outside this ledger.
"""

from dataclasses import dataclass
from types import MappingProxyType

from suites.cache.l2.testbenches.stash_prefetcher.transactions import Accepted, Hint


FIXED_REQUEST = MappingProxyType({
    "qos": 0,
    "tgtID": 0,
    "opcode": 0x22,
    "size": 6,
    "likelyshared": 0,
    "allowRetry": 0,
    "order": 0,
    "pCrdType": 0,
    "memAttr_allocate": 1,
    "memAttr_cacheable": 1,
    "memAttr_device": 0,
    "memAttr_ewa": 1,
    "snpAttr": 1,
    "expCompAck": 0,
})


@dataclass(frozen=True, slots=True)
class Pending:
    hint: Hint
    cycle: int
    epoch: int
    address: int

    @classmethod
    def from_hint(cls, hint, cycle, epoch):
        # Byte address, using the explicitly characterized low-48-bit mapping.
        address = hint.addr % (1 << 48) if hint.expected_addr is None else hint.expected_addr
        return cls(hint, cycle, epoch, address)

    def request_fields(self):
        fields = {**FIXED_REQUEST, "addr": self.address}
        if self.hint.expected_id is not None:
            fields["txnID"] = self.hint.expected_id
        return fields


class TransactionLedger:
    def __init__(self):
        self.epoch = 0
        self.pending = {}
        self.inflight = {}
        self.accepted = {}
        self.generations = {}
        self.completed = set()
        self.dropped = set()
        self.cancelled = set()
        self.offered = set()
        self.consumed_ids = set()

    @property
    def outstanding(self):
        return frozenset(self.pending) | frozenset(item.uid for item in self.inflight.values())

    def offer(self, item):
        self.offered.add(item.hint.uid)
        self.pending[item.hint.uid] = item

    def accept(self, item, *, cycle, txn_id):
        """Bind the checked full ID to a pending UID after an accepted edge."""
        uid = item.hint.uid
        generation = self.generations.get(txn_id, 0) + 1
        self.generations[txn_id] = generation
        # The checker already compared every planned field and validated the
        # full ID. This credential needs no request snapshot from the DUT.
        fields = MappingProxyType({**item.request_fields(), "txnID": txn_id})
        result = Accepted(uid, item.epoch, generation, cycle, txn_id, fields)
        self.pending.pop(uid)
        self.accepted[uid] = self.inflight[txn_id] = result
        self.consumed_ids.discard(txn_id)
        return result

    def consume(self, receipt):
        self.inflight.pop(receipt.txn_id)
        self.completed.add(receipt.uid)
        self.consumed_ids.add(receipt.txn_id)

    def drop(self, uid):
        self.pending.pop(uid)
        self.dropped.add(uid)

    def reset(self):
        self.cancelled.update(self.outstanding)
        self.pending.clear()
        self.inflight.clear()
        self.generations.clear()
        self.consumed_ids.clear()
        self.epoch += 1
