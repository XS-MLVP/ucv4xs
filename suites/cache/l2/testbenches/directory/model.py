"""Predict ordinary Directory responses from controlled input history.

Scope is public-292ba8ef6 / DefaultConfig. The design spec's P-LOOKUP and
P-WRITE and the verification spec's S-LOOKUP-HISTORY and S-WRITE-ISOLATION
define the leaf sample used here. The accepted inputs/docs/directory.md
describes lookup and independent updates and leaves the producer contract
open. The expected values come from the supplied writes and the requested
identity. The model applies set membership and independent field updates.

Keys are full 10-bit logical set indices and way numbers 0..7. Tags are
30-bit values. Metadata is one named ten-field payload per way, separate
from tag codewords and error outputs. State zero denotes an invalid way in
this sample. Each lookup requires metadata for all eight ways and written
tags for all valid ways. A new model starts with unknown storage each reset
epoch. Duplicate valid tags in the queried set fall under OPEN-003.

The agent predicts from history before E0, checks the actual input frame,
queues a response only for an accepted read and records writes after checking
their input intent. A write updates the predicted history for later reads.
Actual storage change requires a distinguishable readback at the target and
isolation requires reads of the unselected controls. The model leaves miss
selection/sidebands (OPEN-002/003), reset retention (OPEN-001), replacement
(OPEN-004), error handling (OPEN-005) and MBIST (OPEN-006) open.

Fixed samples for the later model self-check
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Write invalid metadata to every unlisted way of each set below. All reads
use replacer_info=(1, 4, 0, 0) and the returned set is the requested set.
Define M as Metadata(state=1, alias=1, accessed=1), N as the same payload
with alias=2, S as Metadata(state=1, alias=3), and T as Metadata(state=1).
Unspecified fields are zero.

* Set 12, way 3 contains 0x2155/M, way 4 contains 0x13579/S, and invalid
  way 7 has written tag 0x8123. Set 13, way 0 contains 0x20002155/S. Set
  14, way 7 contains 0x20002155/T. The other valid entries in this list
  distinguish adjacent sets, both banks and different ways.
* In set 12, 0x2155 hits way 3 with way_oh=0x08, tag=0x2155 and M.
  0x8123 misses (invalid_same_tag). 0x20002155 misses (different_tag);
  it differs from 0x2155 only in bit 29. A way chosen by state alone,
  a state-blind match, or loss of tag bit 29 changes these results.
* TagWrite(12, 3, 0x20002155) changes the hit at way 3 to that tag, still
  with M. Querying 0x2155 now misses. MetaWrite(12, 3, N) changes only the
  payload to N, retaining the new tag and way. Skipped writes, changing
  both fields, and selecting the wrong way give different readbacks.
* Re-read the way 4 sentinel in set 12 and the sentinels in sets 13 and
  14 after each write. They remain hits with tags as initialized,
  way_oh=0x10, 0x01 and 0x80 and payloads S, S and T respectively. These
  reads distinguish a write to the wrong set or an unselected way.
* Compare the post-MetaWrite hit at E1 against the literal answer above.
  In separate controls, substitute set=13, way=4, way_oh=0x10, or
  meta.alias=1. Each fails at its named field while other fields agree.
  For either miss, vary way/tag/meta without changing the result. Changing
  hit to one or changing the set must still fail at E1.
* Query a fresh model, a set missing one metadata write, and a set with
  valid metadata but an unwritten tag. Each is an unknown-prestate error.
  With two valid copies of one tag in a set, both a read for that tag and
  a read for a different tag are outside the ordinary sample.
"""

from dataclasses import asdict

from suites.cache.l2.testbenches.directory.transactions import ColdRefill, FullSetRefill, MetaWrite, Read, TagWrite


class DirectoryModel:
    def __init__(self):
        self.tags = {}
        self.metadata = {}
        self.psel = 512

    def record_write(self, write: TagWrite | MetaWrite):
        """Record a checked single-way input intent in the expected history."""
        if isinstance(write, TagWrite):
            self.tags[write.set_index, write.way] = write.tag
        elif isinstance(write, MetaWrite):
            self.metadata[write.set_index, write.way] = write.meta
        else:
            raise TypeError(f"Unsupported write: {write!r}")

    def expect(self, read: Read):
        """Return compared fields and lookup class for the current prestate."""
        if not isinstance(read, (Read, ColdRefill)):
            raise TypeError("Directory prediction requires a supported read")

        valid_by_tag = {}
        invalid_match = False
        for way in range(8):
            key = read.set_index, way
            if key not in self.metadata:
                raise ValueError(f"Read prestate is unknown at set={read.set_index}, way={way}")
            meta = self.metadata[key]
            if meta.state == 0:
                invalid_match |= self.tags.get(key) == read.tag
                continue
            if key not in self.tags:
                raise ValueError(f"Valid entry lacks a written tag at {key}")
            tag = self.tags[key]
            if tag in valid_by_tag:
                previous_way, _ = valid_by_tag[tag]
                raise ValueError(
                    f"Duplicate valid tags fall outside the ordinary lookup contract: "
                    f"set={read.set_index}, tag={tag:#x}, ways={previous_way},{way}"
                )
            valid_by_tag[tag] = way, meta

        if isinstance(read, FullSetRefill):
            if len(valid_by_tag) != read.ordinal or read.tag in valid_by_tag:
                raise ValueError("Full-set refill requires the reviewed occupancy and a missing target")
        elif isinstance(read, ColdRefill):
            if not read.parent and valid_by_tag:
                raise ValueError("Cold refill requires all eight ways to be invalid")
            if read.parent and (len(valid_by_tag) > 1 or read.tag in valid_by_tag):
                raise ValueError("Bound parent refill requires a cold target with at most one live neighbor")
        entry = valid_by_tag.get(read.tag)
        outcome = {"set": read.set_index, "replacer_info": read.replacer_info, "hit": entry is not None}
        if entry is None:
            return outcome, "invalid_same_tag" if invalid_match else "different_tag"

        way, meta = entry
        outcome.update(tag=read.tag, way=way, way_oh=1 << way, meta=asdict(meta))
        return outcome, "unique_hit"


    def refill_candidates(self, read):
        """Compute eligible invalid ways from the fully known pre-E0 write history."""
        if not read.parent:
            return frozenset({0})
        if isinstance(read, FullSetRefill) and read.ordinal == 8:
            return frozenset(range(8))
        return frozenset(way for way in range(8) if not self.metadata[read.set_index, way].state)

    def refill_victims(self, read):
        """Freeze every eligible live victim from checked input writes before E0."""
        if not isinstance(read, FullSetRefill) or read.ordinal != 8:
            return None
        return {way: (self.tags[read.set_index, way], self.metadata[read.set_index, way])
                for way in range(8)}

    def predict_cold_refill_psel(self, refill: ColdRefill):
        """Use the operator's address partition rule within the unsaturated sample."""
        high, low = divmod(refill.set_index, 32)
        change = int(high == low) - int(high + low == 31)
        next_value = self.psel + change
        if not 0 < next_value < 1023:
            raise ValueError("Cold refill counter prediction is outside the reviewed range")
        return next_value
