"""Functional coverage model for the WbFuBusyTable real RTL DUT.

Every formal group maps one behavior family from
``docs/spec/design/WbFuBusyTable.md`` to requirement, checkpoint and scenario
IDs from the design/verification specifications:

* ``wbfubusytable.shift``   - G-SHIFT / R-SHIFT, R-OUTPUT / C-SHIFT /
  COV-SHIFT, COV-NORMAL / SC-SHIFT-IDLE, SC-SHIFT-K0, SC-SHIFT-MID,
  SC-SHIFT-K11.
* ``wbfubusytable.set``     - G-SET / R-SET / C-SET-INDEX / COV-INDEX,
  COV-NORMAL / SC-SET-INRANGE, SC-SET-OOB, SC-SET-DUP.
* ``wbfubusytable.channel`` - G-CHANNEL / R-CHANNEL / C-CHANNEL-INDEP /
  COV-INDEP / SC-CH-DIFF, SC-CH-SAME, SC-CH-SINGLE.
* ``wbfubusytable.reset``   - G-RESET / R-RESET / C-RESET / COV-RESET /
  SC-RESET-NONZERO, SC-RESET-IDLE.
* ``wbfubusytable.boundary``- G-SHIFT, G-SET / COV-BOUNDARY / the 12-bit full
  window, only-bit11 and only-bit0 boundaries from C-SHIFT and C-SET-INDEX.

The observation object is the registered 12-bit ``out_fuBusyTable_3`` /
``out_fuBusyTable_4`` value together with the accepted ``valid`` / ``bits``
sampled on the same non-reset rising edge.  A monitor snapshot (not the test
scenario label) supplies the fields at sample time; sample wiring lives in the
environment/monitor path added in the coverage-point implementation substage.

``wbfubusytable.selftest.model`` is an auxiliary local self-check group.  It is
instantiated with ``capture=False`` so its local-match bins stay out of the
formal functional coverage report while still driving assertions in the
coverage self-check.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


COV_SHIFT = CoverGroupDef(
    "wbfubusytable.shift",
    (
        CoverPointDef(
            "visible_cycles",
            {
                "idle_no_set": Bin.values(0),
                "k0_one_cycle": Bin.values(1),
                "mid_three_cycles": Bin.values(3),
                "k11_twelve_cycles": Bin.values(12),
            },
            description=(
                "R-SHIFT / C-SHIFT / COV-SHIFT: 1-based age of the oldest "
                "still-visible accepted in-range set bit on ch3, counted up to "
                "k+1 edges and continuing across a second overlapping set; "
                "scenarios SC-SHIFT-IDLE, SC-SHIFT-K0, SC-SHIFT-MID, SC-SHIFT-K11"
            ),
        ),
        CoverPointDef(
            "set_bits_after_edge",
            {
                "no_bits": Bin.values(0),
                "single_bit": Bin.values(1),
                "two_bits_overlap": Bin.values(2),
            },
            description=(
                "R-SHIFT / R-OUTPUT / C-SHIFT: popcount of out_fuBusyTable_3 "
                "sampled after the non-reset rising edge; bit0/bit11 boundaries "
                "and duplicated in-range sets use the same observation domain"
            ),
        ),
        CoverPointDef(
            "shifted_bit_lane",
            {
                "none_visible": Bin.values(0),
                "bit0_min": Bin.values(1),
                "middle_lane": Bin.values(2),
                "bit11_max": Bin.values(0x800),
            },
            description=(
                "R-SHIFT / C-SHIFT / COV-SHIFT: lowest visible set-bit lane of "
                "out_fuBusyTable_3 after an edge; distinguishes k=0, k=2, "
                "k=11 movement and right-shift direction"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "visible_cycles_x_set_bits",
            ("visible_cycles", "set_bits_after_edge"),
            include=(
                ("idle_no_set", "no_bits"),
                ("k0_one_cycle", "single_bit"),
                ("mid_three_cycles", "single_bit"),
                ("mid_three_cycles", "two_bits_overlap"),
                ("k11_twelve_cycles", "single_bit"),
                ("k11_twelve_cycles", "two_bits_overlap"),
            ),
            description=(
                "COV-SHIFT / C-SHIFT: k+1 visibility crossed with actual "
                "popcount; only contract-reachable combinations are normal bins"
            ),
        ),
    ),
    goal=100.0,
    description="G-SHIFT | R-SHIFT,R-OUTPUT | C-SHIFT | COV-SHIFT,COV-NORMAL",
)


COV_SET = CoverGroupDef(
    "wbfubusytable.set",
    (
        CoverPointDef(
            "set_index",
            {
                "idx_0": Bin.values(0),
                "idx_5": Bin.values(5),
                "idx_11": Bin.values(11),
                "idx_12_oob": Bin.values(12),
                "idx_15_oob": Bin.values(15),
            },
            description=(
                "R-SET / C-SET-INDEX / COV-INDEX / COV-NORMAL: accepted 4-bit "
                "bits value on the sampled edge; scenarios SC-SET-INRANGE, "
                "SC-SET-OOB, SC-INPUT-ACCEPT"
            ),
        ),
        CoverPointDef(
            "set_response",
            {
                "shift_only_no_set": Bin.values(0),
                "inrange_single_bit": Bin.values(1),
                "oob_accept_no_set": Bin.values(2),
            },
            description=(
                "R-SET / C-SET-INDEX / COV-INDEX: in-range bits 0..11 set one "
                "lane while bits 12..15 are accepted without a set; compared "
                "against the independent next-window reference"
            ),
        ),
        CoverPointDef(
            "repeat_case",
            {
                "single_set": Bin.values(0),
                "duplicate_same_index": Bin.values(1),
                "overlap_after_shift": Bin.values(2),
            },
            description=(
                "R-SET / C-SET-INDEX / SC-SET-DUP: repeated or shifted-overlap "
                "set stays a single 1 bit with no count and no carry"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "set_index_x_response",
            ("set_index", "set_response"),
            include=(
                ("idx_0", "inrange_single_bit"),
                ("idx_5", "inrange_single_bit"),
                ("idx_11", "inrange_single_bit"),
                ("idx_12_oob", "oob_accept_no_set"),
                ("idx_15_oob", "oob_accept_no_set"),
            ),
            description=(
                "COV-INDEX / C-SET-INDEX: 0/5/11 in-range lanes crossed with "
                "single-bit set; 12/15 crossed with accepted no-set"
            ),
        ),
    ),
    goal=100.0,
    description="G-SET | R-SET | C-SET-INDEX | COV-INDEX,COV-NORMAL",
)


COV_CHANNEL = CoverGroupDef(
    "wbfubusytable.channel",
    (
        CoverPointDef(
            "ch3_valid",
            {
                "ch3_idle": Bin.values(0),
                "ch3_set": Bin.values(1),
            },
            description=(
                "R-CHANNEL / C-CHANNEL-INDEP / COV-INDEP: ch3 "
                "in_fromIssueQueue_3_valid sampled on the non-reset edge"
            ),
        ),
        CoverPointDef(
            "ch4_valid",
            {
                "ch4_idle": Bin.values(0),
                "ch4_set": Bin.values(1),
            },
            description=(
                "R-CHANNEL / C-CHANNEL-INDEP / COV-INDEP: ch4 "
                "in_fromIssueQueue_4_valid sampled on the non-reset edge"
            ),
        ),
        CoverPointDef(
            "channel_case",
            {
                "both_idle": Bin.values(0),
                "single_channel": Bin.values(1),
                "both_different_index": Bin.values(2),
                "both_same_index": Bin.values(3),
            },
            description=(
                "R-CHANNEL / C-CHANNEL-INDEP / COV-INDEP: scenarios "
                "SC-CH-DIFF, SC-CH-SAME, SC-CH-SINGLE; distinguishes shared "
                "single-table or cross-channel crosstalk"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "ch3_valid_x_ch4_valid",
            ("ch3_valid", "ch4_valid"),
            description=(
                "COV-INDEP / C-CHANNEL-INDEP: independent same-edge channel "
                "activity cross; each channel compared with its own history"
            ),
        ),
    ),
    goal=100.0,
    description="G-CHANNEL | R-CHANNEL | C-CHANNEL-INDEP | COV-INDEP",
)


COV_RESET = CoverGroupDef(
    "wbfubusytable.reset",
    (
        CoverPointDef(
            "reset_phase",
            {
                "assert_from_nonzero": Bin.values(1),
                "assert_from_idle": Bin.values(2),
                "held_with_valid": Bin.values(3),
                "release_rebuild": Bin.values(4),
            },
            description=(
                "R-RESET / C-RESET / COV-RESET: scenarios SC-RESET-NONZERO and "
                "SC-RESET-IDLE covering asynchronous assertion, held valid and "
                "release rebuild phases"
            ),
        ),
        CoverPointDef(
            "reset_window_value",
            {
                "cleared_zero": Bin.values(0),
                "rebuild_bit0": Bin.values(0x001),
                "rebuild_bit1": Bin.values(0x002),
            },
            description=(
                "R-RESET / C-RESET: out_fuBusyTable_3 value at an asynchronous "
                "assert sample and after the first post-release set; a residual "
                "non-zero is a comparison failure, not a normal coverage target"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "reset_phase_x_window",
            ("reset_phase", "reset_window_value"),
            include=(
                ("assert_from_nonzero", "cleared_zero"),
                ("assert_from_idle", "cleared_zero"),
                ("held_with_valid", "cleared_zero"),
                ("release_rebuild", "rebuild_bit0"),
                ("release_rebuild", "rebuild_bit1"),
            ),
            description=(
                "COV-RESET / C-RESET: assertion/held/release phase crossed with "
                "the contract-cleared or post-release rebuild window value"
            ),
        ),
    ),
    goal=100.0,
    description="G-RESET | R-RESET | C-RESET | COV-RESET",
)


COV_BOUNDARY = CoverGroupDef(
    "wbfubusytable.boundary",
    (
        CoverPointDef(
            "ch3_window_pattern",
            {
                "empty": Bin.values(0x000),
                "only_bit0": Bin.values(0x001),
                "only_bit11": Bin.values(0x800),
                "full_ones": Bin.values(0xFFF),
            },
            description=(
                "COV-BOUNDARY / C-SHIFT / C-SET-INDEX: ch3 full-window and "
                "extreme single-bit patterns from out_fuBusyTable_3"
            ),
        ),
        CoverPointDef(
            "ch4_window_pattern",
            {
                "empty": Bin.values(0x000),
                "only_bit0": Bin.values(0x001),
                "only_bit11": Bin.values(0x800),
                "full_ones": Bin.values(0xFFF),
            },
            description=(
                "COV-BOUNDARY / C-SHIFT / C-SET-INDEX: ch4 full-window and "
                "extreme single-bit patterns from out_fuBusyTable_4"
            ),
        ),
        CoverPointDef(
            "boundary_class",
            {
                "empty": Bin.values(0),
                "bit0_min": Bin.values(1),
                "bit11_max": Bin.values(2),
                "full_window": Bin.values(3),
            },
            description=(
                "COV-BOUNDARY: monitor classification of the observed 12-bit "
                "window; full window and only-bit11/only-bit0 extremes"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "ch3_pattern_x_ch4_pattern",
            ("ch3_window_pattern", "ch4_window_pattern"),
            description=(
                "COV-INDEP / COV-BOUNDARY: both channel window patterns crossed "
                "to detect shared-bit or cross-channel contamination at extremes"
            ),
        ),
    ),
    goal=100.0,
    description="COV-BOUNDARY | G-SHIFT,G-SET | C-SHIFT,C-SET-INDEX",
)


COV_MODEL_SELFCHECK = CoverGroupDef(
    "wbfubusytable.selftest.model",
    (
        CoverPointDef(
            "next_window_match",
            {
                "match": Bin.values(1),
                "mismatch": Bin.values(0),
            },
            description=(
                "aux self-check (capture=False): monitor snapshot after-value "
                "against the independent right-shift reference; local assertion, "
                "not formal coverage"
            ),
        ),
        CoverPointDef(
            "index_rule_match",
            {
                "in_range_single_bit": Bin.values(1),
                "oob_no_set": Bin.values(2),
                "mismatch": Bin.values(0),
            },
            description=(
                "aux self-check (capture=False): bits 0..11 vs 12..15 rule "
                "against the independent reference, not formal coverage"
            ),
        ),
    ),
    goal=100.0,
    description="aux self-check | capture=False | not formal coverage credit",
)


CHECKPOINT_IDS = (
    "C-SHIFT",
    "C-SET-INDEX",
    "C-CHANNEL-INDEP",
    "C-RESET",
    "C-OUTPUT",
    "C-INPUT",
)

COVERAGE_TRACE = (
    {
        "checkpoint": "C-SHIFT",
        "requirements": ("R-SHIFT", "R-OUTPUT"),
        "behavior_group": "G-SHIFT",
        "groups": ("wbfubusytable.shift",),
        "scenarios": (
            "SC-SHIFT-IDLE",
            "SC-SHIFT-K0",
            "SC-SHIFT-MID",
            "SC-SHIFT-K11",
        ),
        "legal_stimulus": (
            "reset=0; one accepted ch3 valid=1,bits=0/2/11 then valid=0"
        ),
        "sample_event": (
            "after every non-reset rising edge, sampling the registered "
            "out_fuBusyTable_3/4 window and accepted bits/valid"
        ),
        "comparison": (
            "monitor after-window vs independent next={1'b0,prev[11:1]} merged "
            "with the in-range set mask; visible-cycle rule k+1"
        ),
        "completion": (
            "13 idle edges after the k=11 set has moved out; no extra set, "
            "residual bit or unexplained transition"
        ),
    },
    {
        "checkpoint": "C-SET-INDEX",
        "requirements": ("R-SET",),
        "behavior_group": "G-SET",
        "groups": ("wbfubusytable.set",),
        "scenarios": (
            "SC-SET-INRANGE",
            "SC-SET-OOB",
            "SC-SET-DUP",
            "SC-INPUT-ACCEPT",
        ),
        "legal_stimulus": (
            "reset=0; ch3 valid=1 with bits=0/5/11/12/15, plus duplicate and "
            "shifted-overlap sets; valid=0 edges keep bits stable"
        ),
        "sample_event": (
            "after the accepted non-reset rising edge, sampling the registered "
            "window and the accepted bits value; bits index is only sampled "
            "for valid=1 edges"
        ),
        "comparison": (
            "monitor vs independent (16'h1<<bits)[11:0] OR shift result; "
            "in-range one bit, 12..15 accepted with no set"
        ),
        "completion": (
            "duplicate/overlap set stays a single 1 with no count or carry; "
            "out-of-range set matches the valid=0 control"
        ),
    },
    {
        "checkpoint": "C-CHANNEL-INDEP",
        "requirements": ("R-CHANNEL",),
        "behavior_group": "G-CHANNEL",
        "groups": ("wbfubusytable.channel",),
        "scenarios": ("SC-CH-DIFF", "SC-CH-SAME", "SC-CH-SINGLE"),
        "legal_stimulus": (
            "reset=0; both channels valid with different/same bits, then only "
            "one channel valid while the other stays valid=0"
        ),
        "sample_event": (
            "after each non-reset rising edge, sampling both registered "
            "windows and both valid/bits inputs on the same edge"
        ),
        "comparison": (
            "each channel vs its own independent history; no shared table or "
            "cross-channel crosstalk"
        ),
        "completion": (
            "both channels drain to zero; the undriven channel never contains "
            "the other channel's unique set bit"
        ),
    },
    {
        "checkpoint": "C-RESET",
        "requirements": ("R-RESET",),
        "behavior_group": "G-RESET",
        "groups": ("wbfubusytable.reset",),
        "scenarios": ("SC-RESET-NONZERO", "SC-RESET-IDLE"),
        "legal_stimulus": (
            "non-reset edges make both windows non-zero; reset is raised "
            "between edges, held with valid=1, then released before a new set"
        ),
        "sample_event": (
            "asynchronous reset assert delta (no clock edge), held period with "
            "valid=1, and the first post-release non-reset rising edge"
        ),
        "comparison": (
            "monitor vs independent reset contract: both outputs zero while "
            "reset is high, old bits do not reappear, release rebuilds from 0"
        ),
        "completion": (
            "assert-delta, held-with-valid and post-release samples all match; "
            "a residual non-zero is a comparison failure"
        ),
    },
    {
        "checkpoint": "C-OUTPUT",
        "requirements": ("R-OUTPUT",),
        "behavior_group": "G-SHIFT",
        "groups": ("wbfubusytable.shift",),
        "scenarios": ("SC-OUTPUT-PHASE", "SC-OUTPUT-HOLD"),
        "legal_stimulus": (
            "reset=0; establish bits=8 before the edge, sample before/after "
            "the edge, then hold valid=0 across a low phase"
        ),
        "sample_event": (
            "before the registered rising edge and after it; multiple samples "
            "inside one clock period without an edge"
        ),
        "comparison": (
            "pre-edge output must not follow the pending input; post-edge "
            "value is the new registered window; one update per edge"
        ),
        "completion": (
            "pre-edge and post-edge samples both match; output holds between "
            "edges and no valid/ready handshake is observed"
        ),
    },
    {
        "checkpoint": "C-INPUT",
        "requirements": ("R-INPUT",),
        "behavior_group": "G-INTERFACE",
        "groups": ("wbfubusytable.set", "wbfubusytable.channel"),
        "scenarios": ("SC-INPUT-ACCEPT", "SC-INPUT-NO-HANDSHAKE"),
        "legal_stimulus": (
            "stable valid/bits before the edge for valid=0 and valid=1 with "
            "bits=0/11/12/15; no ready or completion expectation"
        ),
        "sample_event": (
            "after each non-reset rising edge, sampling both registered "
            "windows and the accepted input levels"
        ),
        "comparison": (
            "independent registered-window contract; valid=1 is accepted "
            "without a ready rejection and no handshake signal exists"
        ),
        "completion": (
            "every legal combination advances the window; output never stalls "
            "for a missing handshake and no nonexistent signal is checked"
        ),
    },
)

FORMAL_COVER_GROUPS = (COV_SHIFT, COV_SET, COV_CHANNEL, COV_RESET, COV_BOUNDARY)
SELFTEST_COVER_GROUPS = (COV_MODEL_SELFCHECK,)
COVER_GROUPS = FORMAL_COVER_GROUPS

EDGE_GROUP_NAMES = (
    "wbfubusytable.shift",
    "wbfubusytable.set",
    "wbfubusytable.channel",
    "wbfubusytable.boundary",
)
RESET_GROUP_NAMES = ("wbfubusytable.reset",)
_GROUP_BY_NAME = {group.name: group for group in FORMAL_COVER_GROUPS}

EDGE_SNAPSHOT_FIELDS = tuple(
    point.name
    for name in EDGE_GROUP_NAMES
    for point in _GROUP_BY_NAME[name].points
)
RESET_SNAPSHOT_FIELDS = tuple(
    point.name
    for name in RESET_GROUP_NAMES
    for point in _GROUP_BY_NAME[name].points
)
SNAPSHOT_FIELDS = EDGE_SNAPSHOT_FIELDS + RESET_SNAPSHOT_FIELDS


def instantiate_formal_groups(prefix=""):
    """Instantiate the formal groups for an ``Execution(coverage=[...])``."""
    return tuple(group.instantiate(f"{prefix}{group.name}") for group in FORMAL_COVER_GROUPS)


def instantiate_selftest_groups(prefix=""):
    """Instantiate local self-check groups with ``capture=False``."""
    return tuple(
        group.instantiate(f"{prefix}{group.name}", capture=False)
        for group in SELFTEST_COVER_GROUPS
    )


class CoverageSampler:
    """Sample formal coverage from monitor snapshots on the consumer path.

    The monitor emits one edge snapshot after each non-reset rising edge once
    it has compared the registered windows with the independent reference.
    Asynchronous reset phases use a separate reset snapshot.  Sampling and
    comparison consume the same validated snapshot, so coverage never invents
    a separate observation path.

    ``sample_edge`` covers the shift/set/channel/boundary groups and
    ``sample_reset`` covers the reset group.  The auxiliary self-check group
    is instantiated with ``capture=False`` and never contributes formal counts.
    """

    def __init__(self, prefix="", *, capture_formal=True):
        self._groups = {
            group.name: group.instantiate(f"{prefix}{group.name}", capture=capture_formal)
            for group in FORMAL_COVER_GROUPS
        }
        self._selftest_groups = tuple(
            group.instantiate(f"{prefix}{group.name}", capture=False)
            for group in SELFTEST_COVER_GROUPS
        )

    def _sample_groups(self, names, snapshot, fields):
        missing = [name for name in fields if name not in snapshot]
        if missing:
            raise KeyError(f"coverage snapshot is missing fields: {missing}")
        return tuple(self._groups[name].sample(snapshot) for name in names)

    def sample_edge(self, snapshot):
        """Sample one validated non-reset rising-edge snapshot."""
        return self._sample_groups(
            EDGE_GROUP_NAMES, snapshot, EDGE_SNAPSHOT_FIELDS
        )

    def sample_reset(self, snapshot):
        """Sample one asynchronous reset-phase snapshot."""
        return self._sample_groups(
            RESET_GROUP_NAMES, snapshot, RESET_SNAPSHOT_FIELDS
        )

    def sample(self, snapshot):
        """Convenience alias: a plain manual sample is an edge snapshot."""
        return self.sample_edge(snapshot)

    def report(self):
        """Return the per-group functional coverage reports."""
        return {name: group.report() for name, group in self._groups.items()}



if __name__ == "__main__":
    for _group in FORMAL_COVER_GROUPS + SELFTEST_COVER_GROUPS:
        print(_group.name, [p.name for p in _group.points])
