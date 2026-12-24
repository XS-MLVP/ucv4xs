"""Minimal independent expectations for the MemCtrl basic API.

These are deliberately small, fixed-answer / property oracles for the basic
transaction API self-checks.  They are not a full SSIT/LFST model and they do
not read any DUT output or internal array.

Source and scope
----------------

* `folded_pc_ssid` follows the provided document rule
  `ssid = pc[5:0] ^ pc[9:6]` (P-SSIT-UPDATE).  The independent arithmetic is
  re-derived from the 10-bit PC, not copied from an RTL expression.
* `ssit_hit_after_update` applies only after a single legal update from the
  clean (both endpoints invalid) state, with no later clear and no same-ssid
  load/store strict train.  P-SSIT-UPDATE says a both-miss update writes one
  new allocated ssid to both write ports, but the provided document does not
  say which of the two folded PCs that shared value comes from.  The helper
  therefore accepts only the unambiguous case where both endpoints fold to
  the same ssid.  It then expects `valid=1`, that shared `ssid` and
  `strict=0`; it never guesses an implementation-specific tie-break.
* `dispatch_hit` / `dispatch_hit_after_allocation` apply to a non-store query
  that still sees the caller-supplied item, with `lvpred_disable=0`,
  `no_spec_load=0` and `storeset_wait_store=0`.  `strict_should_wait_for_group`
  derives `strictShouldWait` from the documented P-DISPATCH-WAIT rule: it is
  `notIssuedStoreCount[1]`, i.e. the second bit of the number of valid LFST
  entries in the queried ssid group, so it is 1 exactly when that group holds two
  or more valid items.  A group with one valid item (even one allocated earlier)
  keeps it at 0.
* `redirect_clears` applies the two-case ring comparison of P-LFST-REDIRECT to
  an item and pointer triple from the caller's input history.  It says nothing
  about items the test never created.

The legal-domain contract (R-LEGAL-INPUT) is still open; these helpers use
only conservative in-width values and make no claim about unconfirmed
cross-field encodings.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple


def _bits(value: object, width: int, name: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError("%s must be an int, got %r" % (name, value))
    if value < 0 or value >= (1 << width):
        raise ValueError("%s must fit in %d bit(s), got %d" % (name, width, value))
    return value


def folded_pc_ssid(pc: int) -> int:
    """Return the 6-bit ssid derived from a 10-bit folded PC."""

    _bits(pc, 10, "pc")
    return (pc & 0x3F) ^ ((pc >> 6) & 0x0F)


@dataclass(frozen=True)
class SsitExpectation:
    valid: int
    ssid: int
    strict: int


@dataclass(frozen=True)
class DispatchExpectation:
    should_wait: int
    strict_should_wait: int
    sqidx: Tuple[int, int, int]


def ssit_hit_after_update(ldpc: int, stpc: int) -> SsitExpectation:
    """Expected SSIT read after one legal both-miss update.

    Both the `ldpc` and `stpc` addresses receive the same new allocated ssid.
    The provided document does not independently specify which folded PC that
    shared value comes from, so this helper only covers the unambiguous case
    where `folded_pc_ssid(ldpc) == folded_pc_ssid(stpc)`.  A mismatched pair
    raises `ValueError` instead of encoding an RTL-only tie-break.
    """

    load_ssid = folded_pc_ssid(ldpc)
    store_ssid = folded_pc_ssid(stpc)
    if load_ssid != store_ssid:
        raise ValueError(
            "both-miss allocSsid is not independently specified for "
            "ldpc folded %d != stpc folded %d" % (load_ssid, store_ssid)
        )
    return SsitExpectation(valid=1, ssid=load_ssid, strict=0)


def strict_should_wait_for_group(valid_items: int) -> int:
    """Expected strictShouldWait for a non-store query of one ssid group.

    P-DISPATCH-WAIT sets ``strictShouldWait`` from ``req.valid`` and the non-store
    request flags, AND ``notIssuedStoreCount[1]``.  ``notIssuedStoreCount`` is the
    number of valid (not yet issued) LFST entries in the queried ssid group, so
    bit 1 is set when that count reaches two.  The caller must pass the number of
    valid items it independently believes are in the group; this helper only
    encodes the documented arithmetic.
    """

    if not isinstance(valid_items, int) or isinstance(valid_items, bool):
        raise TypeError("valid_items must be an int, got %r" % (valid_items,))
    if valid_items < 0:
        raise ValueError("valid_items must be non-negative, got %d" % valid_items)
    return 1 if valid_items >= 2 else 0


def dispatch_hit(
    first_flag: int,
    second_flag: int,
    value: int,
    *,
    valid_items: int = 1,
    strict_should_wait: int | None = None,
) -> DispatchExpectation:
    """Expected non-store LFST query that hits one visible item.

    Applies when ``req.valid=1``, ``isstore=0``, ``lvpred_disable=0``,
    ``storeset_wait_store=0`` and ``no_spec_load=0``, and the queried ssid group
    still holds the item identity the caller passes in.  P-DISPATCH-WAIT gives
    ``shouldWait=1``, and the selected sqIdx is that identity because P-LFST-ALLOC
    returns the newest valid item of the group.  ``strictShouldWait`` comes from
    ``req.valid``, non-store and ``notIssuedStoreCount[1]``; the default is
    ``strict_should_wait_for_group(valid_items)``, and an explicit
    ``strict_should_wait`` overrides it.

    The caller owns both the identity choice and the group population count:
    this helper never accepts a value the DUT returned as its own expectation.
    """

    _bits(first_flag, 1, "first_flag")
    _bits(second_flag, 1, "second_flag")
    _bits(value, 6, "value")
    if strict_should_wait is None:
        strict_should_wait = strict_should_wait_for_group(valid_items)
    _bits(strict_should_wait, 1, "strict_should_wait")
    return DispatchExpectation(
        should_wait=1,
        strict_should_wait=strict_should_wait,
        sqidx=(first_flag, second_flag, value),
    )


def dispatch_hit_after_allocation(
    first_flag: int,
    second_flag: int,
    value: int,
    *,
    valid_items: int = 1,
    strict_should_wait: int | None = None,
) -> DispatchExpectation:
    """Expected non-store LFST query hit after a store allocation."""

    return dispatch_hit(
        first_flag,
        second_flag,
        value,
        valid_items=valid_items,
        strict_should_wait=strict_should_wait,
    )


def dispatch_miss() -> DispatchExpectation:
    """Expected LFST query miss for an empty, never-allocated group."""

    return DispatchExpectation(should_wait=0, strict_should_wait=0, sqidx=(0, 0, 0))


def _ring_position(second_flag: int, value: int) -> int:
    _bits(second_flag, 1, "second_flag")
    _bits(value, 6, "value")
    return (second_flag << 6) | value


def redirect_clears(item, pointer) -> bool:
    """Return True when P-LFST-REDIRECT clears ``item`` for ``pointer``.

    ``item`` and ``pointer`` are ``(first_flag, second_flag, value)`` triples.
    The provided document states the ring rule in two cases:

    * equal ``first_flag``: clear when ``(second_flag, value)`` is greater than
      or equal to the pointer's pair, i.e. the item is at least as new;
    * different ``first_flag``: clear when the pair is smaller than the
      pointer's pair, i.e. the item is older across the wrap.

    The pair is the unsigned 7-bit ``{second_flag, value}`` position.  This is a
    direct transcription of the documented prose, not the RTL's single XOR
    expression, so an implementation error cannot be reproduced here by
    construction.  The caller still has to supply the items from its own input
    history; this helper never reads a DUT table.
    """

    item_first, item_second, item_value = item
    pointer_first, pointer_second, pointer_value = pointer
    _bits(item_first, 1, "item.first_flag")
    _bits(pointer_first, 1, "pointer.first_flag")
    item_position = _ring_position(item_second, item_value)
    pointer_position = _ring_position(pointer_second, pointer_value)
    if item_first == pointer_first:
        return item_position >= pointer_position
    return item_position < pointer_position


__all__ = [
    "DispatchExpectation",
    "SsitExpectation",
    "dispatch_hit",
    "dispatch_hit_after_allocation",
    "dispatch_miss",
    "folded_pc_ssid",
    "redirect_clears",
    "ssit_hit_after_update",
    "strict_should_wait_for_group",
]



def dispatch_wait(
    *,
    hit: bool,
    req_valid: int,
    isstore: int,
    storeset_wait_store: int,
    lvpred_disable: int,
    no_spec_load: int,
    earlier_bundle_store: bool = False,
) -> int:
    """Return the documented shouldWait for one request.

    The trim rule from P-DISPATCH-WAIT / R-DISPATCH-WAIT is::

        shouldWait = ((hit or earlier_same_bundle_store)
                      and req.valid
                      and (~isstore or storeset_wait_store)
                      and ~lvpred_disable) or no_spec_load

    The caller supplies every boolean from its own input history.  This helper
    only encodes the documented combination, never an RTL operator order.
    """

    hit_or_earlier = bool(hit) or bool(earlier_bundle_store)
    allowed = (
        hit_or_earlier
        and bool(req_valid)
        and ((not isstore) or bool(storeset_wait_store))
        and (not lvpred_disable)
    )
    return 1 if (allowed or bool(no_spec_load)) else 0


class LfstModel:
    """Independent 64-group, 2-way LFST shadow built only from inputs.

    Each group keeps at most two entries in allocation order.  The LFST write
    pointer alternates per allocation and is independent of clears, so a third
    allocation overwrites the oldest entry -- exactly the documented two-way
    behaviour.  Identity is the sqIdx triple, never a physical way.
    """

    def __init__(self, groups: int = 64, ways: int = 2) -> None:
        self.groups = groups
        self.ways = ways
        self._items: dict = {}
        self._seq = 0

    def _slot(self, ssid: int):
        _bits(ssid, 6, "ssid")
        return self._items.setdefault(ssid, [])

    def allocate(self, ssid: int, sqidx) -> int:
        """Allocate one item, evicting the oldest way when the group is full."""

        item = tuple(sqidx)
        self._seq += 1
        slot = self._slot(ssid)
        slot.append((self._seq, item))
        while len(slot) > self.ways:
            slot.pop(0)
        return self._seq

    def clear(self, ssid: int, sqidx=None) -> bool:
        """Clear one matching item, or the whole group when sqidx is omitted."""

        slot = self._items.get(ssid)
        if not slot:
            return False
        if sqidx is None:
            del self._items[ssid]
            return True
        target = tuple(sqidx)
        for index, (_, item) in enumerate(slot):
            if item == target:
                slot.pop(index)
                return True
        return False

    def redirect(self, pointer) -> list:
        """Apply the P-LFST-REDIRECT ring rule to every held item."""

        cleared = []
        for ssid in list(self._items):
            kept = []
            for seq, item in self._items[ssid]:
                if redirect_clears(item, pointer):
                    cleared.append((ssid, item))
                else:
                    kept.append((seq, item))
            self._items[ssid] = kept
        return cleared

    def valid_items(self, ssid: int) -> int:
        return len(self._items.get(ssid, []))

    def newest(self, ssid: int):
        slot = self._items.get(ssid)
        return slot[-1][1] if slot else None

    def items(self, ssid: int) -> list:
        return [item for _, item in self._items.get(ssid, [])]

    def query(self, ssid: int):
        """Return (hit, newest_sqidx) for one group."""

        newest = self.newest(ssid)
        return (1 if newest is not None else 0, newest)

    def bundle_wait(
        self,
        ops,
        *,
        storeset_wait_store: int = 0,
        lvpred_disable: int = 0,
        no_spec_load: int = 0,
    ) -> list:
        """Expected resp for a same-edge bundle; commits its stores.

        Each op mapping carries isstore, ssid and sqidx.  Table entries from
        before the bundle are kept distinct from stores issued earlier in the
        same bundle, matching the documented hit/same-bundle split.  The triple
        for a non-store request with more than one earlier same-ssid store is
        left to the RTL priority (OD-02); callers must not score it there.
        """

        decisions = []
        pending_count: dict = {}
        pending_newest: dict = {}
        for op in ops:
            ssid = op["ssid"]
            isstore = int(op["isstore"])
            table = self.valid_items(ssid)
            earlier = pending_count.get(ssid, 0)
            wait = dispatch_wait(
                hit=table > 0,
                req_valid=1,
                isstore=isstore,
                storeset_wait_store=storeset_wait_store,
                lvpred_disable=lvpred_disable,
                no_spec_load=no_spec_load,
                earlier_bundle_store=earlier > 0,
            )
            strict = 0 if isstore else (1 if (table + earlier) >= 2 else 0)
            if earlier > 0:
                selected = pending_newest.get(ssid)
            elif table > 0:
                selected = self.newest(ssid)
            else:
                selected = None
            decisions.append(
                {
                    "should_wait": wait,
                    "strict_should_wait": strict,
                    "sqidx": selected,
                }
            )
            if isstore:
                pending_count[ssid] = earlier + 1
                pending_newest[ssid] = tuple(op["sqidx"])

        for op in ops:
            if int(op["isstore"]):
                self.allocate(op["ssid"], tuple(op["sqidx"]))
        return decisions


__all__ = __all__ + ["LfstModel", "dispatch_wait"]


class SsitShadow:
    """Independent 1024-entry SSIT shadow built only from accepted updates.

    The update rule is the documented two-write-port behaviour:

    * both endpoints already valid -> both receive the smaller old ssid;
    * exactly one endpoint valid -> that old ssid is propagated to both;
    * both endpoints invalid -> one new ssid is allocated.  The provided
      document does not say which folded PC wins when the two endpoints fold
      differently, so this shadow raises instead of inventing a tie-break;
      callers therefore pass an alias pair that folds to the same ssid.

    The shadow intentionally models no strict train: the constrained-random
    cases only use it where no load/store same-ssid strict event is driven, so
    the documented strict value is 0 and the caller compares that explicitly.
    No DUT output or internal array is read here.
    """

    def __init__(self, size: int = 1024) -> None:
        self._entries = [None] * size

    def update(self, ldpc: int, stpc: int) -> int:
        _bits(ldpc, 10, "ldpc")
        _bits(stpc, 10, "stpc")
        load = self._entries[ldpc]
        store = self._entries[stpc]
        if load is not None and store is not None:
            folded = min(load, store)
        elif load is not None:
            folded = load
        elif store is not None:
            folded = store
        else:
            load_fold = folded_pc_ssid(ldpc)
            store_fold = folded_pc_ssid(stpc)
            if load_fold != store_fold:
                raise ValueError(
                    "both-miss update needs an equal-fold alias pair, got "
                    "%d/%d -> %d/%d"
                    % (ldpc, stpc, load_fold, store_fold)
                )
            folded = load_fold
        self._entries[ldpc] = folded
        self._entries[stpc] = folded
        return folded

    def ssid(self, address: int):
        """Return the modelled ssid, or None when the address is invalid."""

        _bits(address, 10, "address")
        return self._entries[address]


__all__ = __all__ + ["SsitShadow"]
