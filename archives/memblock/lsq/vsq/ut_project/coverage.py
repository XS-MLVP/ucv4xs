"""Functional coverage model for the VirtualStoreQueue Toffee UT project.

Traceability (derive mode, no confirmed independent document):
- Design spec: ut_project/docs/spec/design/VirtualStoreQueue.md
  9 behavior groups (G-ADMIT, G-ENDPTR, G-RETIRE, G-PRECOMMIT, G-RELEASE,
  G-REDIRECT, G-RESET, G-CAPACITY, G-EMPTY), 17 requirements and 17 checkpoints.
- Verification spec: ut_project/docs/spec/verification/VirtualStoreQueue.md
  behavior_matrix and 35 S-* scenarios. Only active scenarios are encoded as
  normal bins; deferred/open/out-of-domain scenarios remain traceable in the
  descriptions and are not fabricated as passing coverage.

Sampling contract:
- Formal groups use capture=True (default) so they are merged into the
  RunToffee functional coverage JSON under instance names "virtualstorequeue.*".
- G-EMPTY uses passive pin binding: bind(trigger=RisingEdge(dut.clock), fields=...)
  and Execution(backend, coverage=[group]).
- The remaining formal groups sample immutable monitor/scoreboard snapshots via
  group.sample(snapshot) in the same consumption path that performs comparison.
  Snapshot keys equal the point names declared below; use NO_EVENT (-1) for a
  field with no event on this sample (no bin matches -1). Never read DUT internal
  registers as an oracle.
- Policy: goal=100.0, weight=1, at_least=1 for every formal point/cross;
  Bin.ignore is used only for explicitly out-of-domain conditions; crosses use
  explicit include sets limited to legal active combinations.
- COVERAGE_SELFTEST is an auxiliary capture=False group for local report checks;
  it is isolated from formal functional coverage.

Checkpoint to behavior-group mapping:
  G-ADMIT: C-ADMIT-ORDER, C-ADMIT-SNAPSHOT, C-ADMIT-REDIRECT-GUARD
  G-ENDPTR: C-ENDPTR-SNAPSHOT, C-ENDPTR-TAIL
  G-RETIRE: C-RETIRE-PREFIX, C-RETIRE-ADVANCE
  G-PRECOMMIT: C-PRECOMMIT-MATCH, C-PRECOMMIT-STATE
  G-RELEASE: C-RELEASE
  G-REDIRECT: C-REDIRECT-CAPTURE, C-REDIRECT-RECOVER
  G-RESET: C-RESET-ASYNC, C-RESET-CONVERGE
  G-CAPACITY: C-CAPACITY-BOUNDS, C-CAPACITY-DOMAIN
  G-EMPTY: C-EMPTY
"""

from toffee import (
    Bin,
    CoverGroupDef,
    CoverPointDef,
    CrossDef,
    Execution,
    RisingEdge,
)

# ---------------------------------------------------------------------------
# Formal coverage groups (one per behavior group)
# ---------------------------------------------------------------------------

ADMIT_GROUP = CoverGroupDef(
    "G-ADMIT",
    (
        CoverPointDef(
            "dispatch_kind",
            {
                "empty_hold": Bin.values(0),
                "single_accept": Bin.values(1),
                "dense_accept": Bin.values(2),
                "sparse_gated": Bin.values(3),
                "gated_only": Bin.values(4),
            },
            description=(
                "C-ADMIT-ORDER / R-ADMIT-ORDER: lane 0..7 compression, "
                "valid&&needAlloc gating and empty-cycle hold "
                "(S-ADMIT-ORDER-DENSE, S-ADMIT-ORDER-SPARSE)"
            ),
        ),
        CoverPointDef(
            "snapshot_exposure",
            {
                "precommit_end": Bin.values(1),
                "redirect_end": Bin.values(2),
                "head_robidx": Bin.values(3),
                "retired_flow": Bin.values(4),
            },
            description=(
                "C-ADMIT-SNAPSHOT / R-ADMIT-SNAPSHOT: accepted ROB identity, "
                "numLsElem and end snapshot exposed via public paths "
                "(S-ADMIT-SNAPSHOT-IDENTITY); S-ADMIT-SNAPSHOT-NUMLSELEM is deferred"
            ),
        ),
        CoverPointDef(
            "num_ls_elem",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "multi": Bin.range(3, 31),
            },
            description=(
                "C-ADMIT-SNAPSHOT / R-ADMIT-SNAPSHOT: candidate legal numLsElem "
                "values 0/1/2 and multi-flow; value 16 remains open/deferred"
            ),
        ),
        CoverPointDef(
            "redirect_guard",
            {
                "legal_dispatch_control": Bin.values(0),
                "same_cycle_raw_redirect_ignored": Bin.ignore(Bin.values(1)),
            },
            description=(
                "C-ADMIT-REDIRECT-GUARD / R-ADMIT-REDIRECT-GUARD: legal dispatch "
                "without raw redirect control; same-cycle raw redirect+dispatch is "
                "out of the inferred legal domain (S-ADMIT-REDIRECT-GUARD deferred)"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "admit_gating_x_legal",
            ("dispatch_kind", "redirect_guard"),
            include=(
                ("empty_hold", "legal_dispatch_control"),
                ("single_accept", "legal_dispatch_control"),
                ("dense_accept", "legal_dispatch_control"),
                ("sparse_gated", "legal_dispatch_control"),
                ("gated_only", "legal_dispatch_control"),
            ),
            description="C-ADMIT-ORDER: gating classes observed in the legal dispatch domain",
        ),
    ),
    goal=100.0,
    description=(
        "G-ADMIT: R-ADMIT-ORDER, R-ADMIT-SNAPSHOT, R-ADMIT-REDIRECT-GUARD; "
        "checkpoints C-ADMIT-ORDER, C-ADMIT-SNAPSHOT, C-ADMIT-REDIRECT-GUARD"
    ),
)

ENDPTR_GROUP = CoverGroupDef(
    "G-ENDPTR",
    (
        CoverPointDef(
            "end_exposure",
            {
                "precommit_bits": Bin.values(0),
                "redirect_bits": Bin.values(1),
                "wrap_value_carry": Bin.values(2),
                "wrap_flag_flip": Bin.values(3),
            },
            description=(
                "C-ENDPTR-SNAPSHOT / R-ENDPTR-SNAPSHOT: 8-bit physical end "
                "snapshot exposed by preCommitPtr.bits or redirectPtr.bits, "
                "including value carry and flag wrap (S-ENDPTR-SNAPSHOT-EXPOSE, "
                "S-ENDPTR-SNAPSHOT-WRAP)"
            ),
        ),
        CoverPointDef(
            "tail_event",
            {
                "hold_no_accept": Bin.values(0),
                "update_dense_last": Bin.values(1),
                "update_sparse_last": Bin.values(2),
                "redirect_priority": Bin.values(3),
            },
            description=(
                "C-ENDPTR-TAIL / R-ENDPTR-TAIL: physicalQueueEnqPtr hold, "
                "last-accepted-lane update and redirectPtr.valid priority "
                "(S-ENDPTR-TAIL-UPDATE, S-ENDPTR-TAIL-REDIRECT); "
                "S-ENDPTR-TAIL-PRIORITY remains deferred"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "G-ENDPTR: R-ENDPTR-SNAPSHOT, R-ENDPTR-TAIL; "
        "checkpoints C-ENDPTR-SNAPSHOT, C-ENDPTR-TAIL"
    ),
)

RETIRE_GROUP = CoverGroupDef(
    "G-RETIRE",
    (
        CoverPointDef(
            "retire_prefix_kind",
            {
                "partial_prefix": Bin.values(0),
                "full8_batch": Bin.values(1),
                "head_boundary": Bin.values(2),
                "isformer_mismatch": Bin.values(3),
                "unallocated_hole": Bin.values(4),
            },
            description=(
                "C-RETIRE-PREFIX / R-RETIRE-PREFIX: contiguous allocated prefix "
                "before ROB head, 8-slot per-cycle limit and boundaries "
                "(S-RETIRE-PREFIX-PARTIAL, S-RETIRE-PREFIX-FULL8)"
            ),
        ),
        CoverPointDef(
            "retire_advance_kind",
            {
                "zero_delta": Bin.values(0),
                "flow_sum_gt_uops": Bin.values(1),
                "virtual_wrap": Bin.values(2),
                "physical_wrap": Bin.values(3),
            },
            description=(
                "C-RETIRE-ADVANCE / R-RETIRE-ADVANCE: retiredPtr advances by "
                "numLsElem flow sum and wraps on full 8-bit pointers "
                "(S-RETIRE-ADVANCE-WRAP); exact multi-stage phase for "
                "S-RETIRE-ADVANCE-FLOWS remains deferred"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "G-RETIRE: R-RETIRE-PREFIX, R-RETIRE-ADVANCE; "
        "checkpoints C-RETIRE-PREFIX, C-RETIRE-ADVANCE"
    ),
)

PRECOMMIT_GROUP = CoverGroupDef(
    "G-PRECOMMIT",
    (
        CoverPointDef(
            "precommit_match_kind",
            {
                "full_equal_match": Bin.values(0),
                "flag_mismatch": Bin.values(1),
                "value_mismatch": Bin.values(2),
                "isformer_mismatch": Bin.values(3),
                "unallocated": Bin.values(4),
            },
            description=(
                "C-PRECOMMIT-MATCH / R-PRECOMMIT-MATCH: full ROB identity "
                "flag/value/isFormer match with allocated entry; each mismatch "
                "class and unallocated control "
                "(S-PRECOMMIT-MATCH-EQUAL, S-PRECOMMIT-MATCH-MISMATCH)"
            ),
        ),
        CoverPointDef(
            "precommit_state_kind",
            {
                "head_no_retire": Bin.values(0),
                "catch_up_deq": Bin.values(1),
                "valid_phase": Bin.values(2),
                "mask_redirect": Bin.values(3),
                "hold_valid_low": Bin.values(4),
            },
            description=(
                "C-PRECOMMIT-STATE / R-PRECOMMIT-STATE: precommit at ROB head "
                "without automatic retire, catch-up to deqPtr and valid phase "
                "(S-PRECOMMIT-STATE-HEAD-NO-RETIRE); S-PRECOMMIT-STATE-MASK open"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "G-PRECOMMIT: R-PRECOMMIT-MATCH, R-PRECOMMIT-STATE; "
        "checkpoints C-PRECOMMIT-MATCH, C-PRECOMMIT-STATE"
    ),
)

RELEASE_GROUP = CoverGroupDef(
    "G-RELEASE",
    (
        CoverPointDef(
            "release_kind",
            {
                "deq_below_end": Bin.values(0),
                "deq_reaches_end": Bin.values(1),
                "deq_beyond_end": Bin.values(2),
                "window8_boundary": Bin.values(3),
            },
            description=(
                "C-RELEASE / R-RELEASE: deqPtr below/reaching/beyond entry end "
                "and 8-slot release window; deqCount port is absent and the "
                "deqPtr-vs-consumption contract remains open/deferred "
                "(S-RELEASE-DEQ-REACHES-END, S-RELEASE-DEQCOUNT-EQUIV)"
            ),
        ),
    ),
    goal=100.0,
    description="G-RELEASE: R-RELEASE; checkpoint C-RELEASE",
)

REDIRECT_GROUP = CoverGroupDef(
    "G-REDIRECT",
    (
        CoverPointDef(
            "redirect_capture_kind",
            {
                "zero_suffix": Bin.values(0),
                "partial_suffix": Bin.values(1),
                "all_suffix": Bin.values(2),
                "level0_boundary": Bin.values(3),
                "level1_boundary": Bin.values(4),
            },
            description=(
                "C-REDIRECT-CAPTURE / R-REDIRECT-CAPTURE: zero/partial/all "
                "cancellable suffix and level boundaries "
                "(S-REDIRECT-CAPTURE-SUFFIX, S-REDIRECT-CAPTURE-CONSECUTIVE deferred)"
            ),
        ),
        CoverPointDef(
            "redirect_recover_kind",
            {
                "survivor_nonempty": Bin.values(0),
                "empty_recover_retired": Bin.values(1),
                "head_retired_walk": Bin.values(2),
                "stall_asserted": Bin.values(3),
                "redirect_ptr_priority": Bin.values(4),
            },
            description=(
                "C-REDIRECT-RECOVER / R-REDIRECT-RECOVER: survivor end, empty "
                "recover, head-retired walk, sqRecoverStall and redirectPtr "
                "priority (S-REDIRECT-RECOVER-SURVIVOR/EMPTY/HEAD-RETIRED deferred)"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "G-REDIRECT: R-REDIRECT-CAPTURE, R-REDIRECT-RECOVER; "
        "checkpoints C-REDIRECT-CAPTURE, C-REDIRECT-RECOVER"
    ),
)

RESET_GROUP = CoverGroupDef(
    "G-RESET",
    (
        CoverPointDef(
            "reset_kind",
            {
                "idle_async_assert": Bin.values(0),
                "active_async_assert": Bin.values(1),
                "recovering_async_assert": Bin.values(2),
                "post_reset_new_txn": Bin.values(3),
            },
            description=(
                "C-RESET-ASYNC / R-RESET-ASYNC: asynchronous reset assertion in "
                "idle, active and recovering states plus post-reset new txn "
                "(S-RESET-ASYNC-IDLE, S-RESET-ASYNC-ACTIVE)"
            ),
        ),
        CoverPointDef(
            "reset_outputs_cleared",
            {
                "all_async_outputs_cleared": Bin.values(15),
            },
            description=(
                "C-RESET-ASYNC / R-RESET-ASYNC: bit mask of public outputs at "
                "reset assertion (empty=1, stall=0, redirectPtr.valid=0, "
                "physicalQueueEnqPtr=0)"
            ),
        ),
        CoverPointDef(
            "converge_kind",
            {
                "idle_edge_converged": Bin.values(0),
                "retired_ptr_zero": Bin.values(1),
                "precommit_valid_low": Bin.values(2),
                "new_txn_after_reset": Bin.values(3),
            },
            description=(
                "C-RESET-CONVERGE / R-RESET-CONVERGE: sync-only registers "
                "converge after idle clock edges and new txn is not polluted "
                "(S-RESET-CONVERGE deferred/open)"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "G-RESET: R-RESET-ASYNC, R-RESET-CONVERGE; "
        "checkpoints C-RESET-ASYNC, C-RESET-CONVERGE"
    ),
)

CAPACITY_GROUP = CoverGroupDef(
    "G-CAPACITY",
    (
        CoverPointDef(
            "capacity_kind",
            {
                "virtual_wrap_128": Bin.values(0),
                "physical_wrap_64": Bin.values(1),
                "cross_half_circle": Bin.values(2),
                "legal_domain": Bin.values(3),
                "out_of_domain_ignored": Bin.ignore(Bin.values(4)),
            },
            description=(
                "C-CAPACITY-BOUNDS / R-CAPACITY-BOUNDS: 128-slot virtual and "
                "64-flow physical pointer wrap and half-circle comparison "
                "(S-CAPACITY-BOUNDS-VIRTUAL, S-CAPACITY-BOUNDS-PHYSICAL); "
                "out-of-domain dispatch is ignored"
            ),
        ),
        CoverPointDef(
            "capacity_domain_kind",
            {
                "legal_producer_observed": Bin.values(0),
                "near_full_ledger": Bin.values(1),
                "recovery_stall_observed": Bin.values(2),
            },
            description=(
                "C-CAPACITY-DOMAIN / R-CAPACITY-DOMAIN: inferred legal producer "
                "domain and near-full/recovery observations without fabricating "
                "ready; S-CAPACITY-DOMAIN-LEGAL open and OUT-OF-DOMAIN ignored"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "G-CAPACITY: R-CAPACITY-BOUNDS, R-CAPACITY-DOMAIN; "
        "checkpoints C-CAPACITY-BOUNDS, C-CAPACITY-DOMAIN"
    ),
)

EMPTY_GROUP = CoverGroupDef(
    "G-EMPTY",
    (
        CoverPointDef(
            "empty_state",
            {
                "empty_high": Bin.values(1),
                "non_empty": Bin.values(0),
            },
            description=(
                "C-EMPTY / R-EMPTY: public io_empty high/non-empty lifecycle "
                "observation (S-EMPTY-LIFECYCLE, S-EMPTY-WRAP)"
            ),
        ),
        CoverPointDef(
            "recover_stall",
            {
                "stall_low": Bin.values(0),
                "stall_high": Bin.values(1),
            },
            description=(
                "C-EMPTY / R-EMPTY: io_sqRecoverStall phase paired with empty "
                "observation; exact redirect rollback phase remains open"
            ),
        ),
        CoverPointDef(
            "redirect_valid",
            {
                "valid_low": Bin.values(0),
                "valid_high": Bin.values(1),
            },
            description=(
                "C-EMPTY / R-EMPTY: public redirectPtr.valid phase paired with "
                "empty observation (S-EMPTY-REDIRECT-ROLLBACK deferred/open)"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "empty_x_stall",
            ("empty_state", "recover_stall"),
            include=(
                ("empty_high", "stall_low"),
                ("non_empty", "stall_low"),
                ("non_empty", "stall_high"),
            ),
            description="C-EMPTY: empty/non-empty crossed with recover stall phase",
        ),
    ),
    goal=100.0,
    description="G-EMPTY: R-EMPTY; checkpoint C-EMPTY",
)

FORMAL_GROUP_DEFS = {
    "G-ADMIT": ADMIT_GROUP,
    "G-ENDPTR": ENDPTR_GROUP,
    "G-RETIRE": RETIRE_GROUP,
    "G-PRECOMMIT": PRECOMMIT_GROUP,
    "G-RELEASE": RELEASE_GROUP,
    "G-REDIRECT": REDIRECT_GROUP,
    "G-RESET": RESET_GROUP,
    "G-CAPACITY": CAPACITY_GROUP,
    "G-EMPTY": EMPTY_GROUP,
}

FORMAL_INSTANCE_NAMES = {
    "G-ADMIT": "virtualstorequeue.admit",
    "G-ENDPTR": "virtualstorequeue.endptr",
    "G-RETIRE": "virtualstorequeue.retire",
    "G-PRECOMMIT": "virtualstorequeue.precommit",
    "G-RELEASE": "virtualstorequeue.release",
    "G-REDIRECT": "virtualstorequeue.redirect",
    "G-RESET": "virtualstorequeue.reset",
    "G-CAPACITY": "virtualstorequeue.capacity",
    "G-EMPTY": "virtualstorequeue.empty",
}

SNAPSHOT_FIELDS = {
    "G-ADMIT": ("dispatch_kind", "snapshot_exposure", "num_ls_elem", "redirect_guard"),
    "G-ENDPTR": ("end_exposure", "tail_event"),
    "G-RETIRE": ("retire_prefix_kind", "retire_advance_kind"),
    "G-PRECOMMIT": ("precommit_match_kind", "precommit_state_kind"),
    "G-RELEASE": ("release_kind",),
    "G-REDIRECT": ("redirect_capture_kind", "redirect_recover_kind"),
    "G-RESET": ("reset_kind", "reset_outputs_cleared", "converge_kind"),
    "G-CAPACITY": ("capacity_kind", "capacity_domain_kind"),
}

NO_EVENT = -1

GROUP_SAMPLING_CONTRACT = {
    "G-ADMIT": {
        "stimulus": "legal idle dispatch lanes 0..7 with valid/needAlloc mixes and unique reqEndPtr; S-ADMIT-ORDER-DENSE/SPARSE/SNAPSHOT-IDENTITY",
        "sample_phase": "dispatch accept edge and public preCommit/redirect/retire exposure phase after independent comparison",
        "valid_condition": "no raw redirect same cycle, idle/allowEnqueue legal producer domain, snapshot taken after comparison",
        "comparison_location": "env monitor/scoreboard snapshot consumer calls sample_admit; tests compare public pointers/empty/headRobIdx",
    },
    "G-ENDPTR": {
        "stimulus": "legal dispatch end snapshots including value carry/flag wrap and redirectPtr.valid recovery",
        "sample_phase": "after preCommitPtr.bits/redirectPtr.bits or physicalQueueEnqPtr public update",
        "valid_condition": "compare only valid payload phases; redirect priority path observed on public redirectPtr.valid",
        "comparison_location": "env monitor/scoreboard snapshot consumer calls sample_endptr after end/tail ledger comparison",
    },
    "G-RETIRE": {
        "stimulus": "legal dispatch >=8 allocated uops and ROB head advance with legal deqPtr progress",
        "sample_phase": "posedge clock registered retiredPtr/empty update window",
        "valid_condition": "public retiredPtr and empty compared with independent prefix/flow ledger",
        "comparison_location": "env monitor/scoreboard snapshot consumer calls sample_retire after retire comparison",
    },
    "G-PRECOMMIT": {
        "stimulus": "legal dispatch with matching/mismatching flag/value/isFormer/unallocated controls and head-equal entry",
        "sample_phase": "after preCommitMoveValid capture on valid preCommitPtr phase",
        "valid_condition": "payload/headRobIdx compared only when valid=1; valid=0 payload not compared",
        "comparison_location": "env monitor/scoreboard snapshot consumer calls sample_precommit after precommit comparison",
    },
    "G-RELEASE": {
        "stimulus": "legal deqPtr progress below/reaching/beyond entry end in active lifecycle scenarios",
        "sample_phase": "after legal deqPtr progress observation with public consequences compared",
        "valid_condition": "no arbitrary static deqPtr; deqCount equivalence remains open/deferred",
        "comparison_location": "env monitor/scoreboard snapshot consumer calls sample_release after public consequence comparison",
    },
    "G-REDIRECT": {
        "stimulus": "legal redirect after dispatch on a different cycle (no same-cycle raw redirect+dispatch)",
        "sample_phase": "public redirectPtr.valid/bits, sqRecoverStall and physicalQueueEnqPtr comparison window",
        "valid_condition": "valid=0 payload not compared; phase contract open items stay deferred",
        "comparison_location": "env monitor/scoreboard snapshot consumer calls sample_redirect after redirect comparison",
    },
    "G-RESET": {
        "stimulus": "active-high async reset in idle/active/recovering states and post-reset legal idle/new txn",
        "sample_phase": "reset assertion instant and post-release idle clock-edge convergence window",
        "valid_condition": "only cleared public outputs and converged retiredPtr/preCommitPtr.valid compared; old sync payload don't-care",
        "comparison_location": "env monitor/scoreboard snapshot consumer calls sample_reset after reset output comparison",
    },
    "G-CAPACITY": {
        "stimulus": "legal producer sequences approaching 128 virtual slots/64 physical flows with pointer wraps",
        "sample_phase": "public pointer wrap/empty/retire/redirect consequence observation",
        "valid_condition": "no out-of-domain full/recovery dispatch; no fabricated ready; capacity block visibility open",
        "comparison_location": "env monitor/scoreboard snapshot consumer calls sample_capacity after capacity ledger comparison",
    },
    "G-EMPTY": {
        "stimulus": "reset idle, dispatch to non-empty, partial/full retire and legal redirect/recovery phases",
        "sample_phase": "every rising edge of dut.clock via bind(trigger=RisingEdge(dut.clock), fields=public pins)",
        "valid_condition": "public io_empty/io_sqRecoverStall/io_toPhysicalQueue_redirectPtr_valid only",
        "comparison_location": "Execution(backend, coverage=[group]) passive sampling; tests compare empty with lifecycle ledger",
    },
}

COVERAGE_MODEL_POLICY = {
    "default_goal": 100.0,
    "default_weight": 1,
    "default_at_least": 1,
    "ignore_policy": "Bin.ignore only for explicitly out-of-domain/unconfirmed conditions; no deletion or goal lowering",
    "cross_policy": "CrossDef include lists restricted to legal active combinations",
}

CHECKPOINT_IDS = (
    "C-ADMIT-ORDER",
    "C-ADMIT-SNAPSHOT",
    "C-ADMIT-REDIRECT-GUARD",
    "C-ENDPTR-SNAPSHOT",
    "C-ENDPTR-TAIL",
    "C-RETIRE-PREFIX",
    "C-RETIRE-ADVANCE",
    "C-PRECOMMIT-MATCH",
    "C-PRECOMMIT-STATE",
    "C-RELEASE",
    "C-REDIRECT-CAPTURE",
    "C-REDIRECT-RECOVER",
    "C-RESET-ASYNC",
    "C-RESET-CONVERGE",
    "C-CAPACITY-BOUNDS",
    "C-CAPACITY-DOMAIN",
    "C-EMPTY",
)


def instantiate_formal_groups():
    """Return fresh formal CoverGroup instances keyed by behavior-group ID."""
    return {
        group_id: group_def.instantiate(FORMAL_INSTANCE_NAMES[group_id])
        for group_id, group_def in FORMAL_GROUP_DEFS.items()
    }


def _sample_snapshot(group, snapshot):
    """Sample one immutable monitor snapshot, filling absent fields with NO_EVENT."""
    fields = SNAPSHOT_FIELDS[group.definition.name]
    payload = {field: snapshot.get(field, NO_EVENT) for field in fields}
    return group.sample(payload)


def sample_admit(group, snapshot):
    """Sample G-ADMIT at the dispatch/precommit/redirect observation phase."""
    return _sample_snapshot(group, snapshot)


def sample_endptr(group, snapshot):
    """Sample G-ENDPTR when tail/end exposure is compared with the ledger."""
    return _sample_snapshot(group, snapshot)


def sample_retire(group, snapshot):
    """Sample G-RETIRE after prefix/advance comparison at the clock phase."""
    return _sample_snapshot(group, snapshot)


def sample_precommit(group, snapshot):
    """Sample G-PRECOMMIT at valid/headRobIdx comparison phase."""
    return _sample_snapshot(group, snapshot)


def sample_release(group, snapshot):
    """Sample G-RELEASE on legal deqPtr progress observations."""
    return _sample_snapshot(group, snapshot)


def sample_redirect(group, snapshot):
    """Sample G-REDIRECT during capture/recovery public-output comparison."""
    return _sample_snapshot(group, snapshot)


def sample_reset(group, snapshot):
    """Sample G-RESET at async assertion and post-reset idle convergence."""
    return _sample_snapshot(group, snapshot)


def sample_capacity(group, snapshot):
    """Sample G-CAPACITY on pointer-wrap and legal-domain observations."""
    return _sample_snapshot(group, snapshot)


def build_empty_execution(backend, dut):
    """Bind G-EMPTY directly to public DUT pins on the rising clock edge."""
    group = EMPTY_GROUP.instantiate(FORMAL_INSTANCE_NAMES["G-EMPTY"])
    group.bind(
        trigger=RisingEdge(dut.clock),
        fields={
            "empty_state": dut.io_empty,
            "recover_stall": dut.io_sqRecoverStall,
            "redirect_valid": dut.io_toPhysicalQueue_redirectPtr_valid,
        },
        strategy="auto",
    )
    return Execution(backend, coverage=[group])


# ---------------------------------------------------------------------------
# Auxiliary coverage self-check group (capture=False, isolated from formal JSON)
# ---------------------------------------------------------------------------

COVERAGE_SELFTEST = CoverGroupDef(
    "coverage_selftest",
    (
        CoverPointDef(
            "sentinel",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
            },
            description="Auxiliary local coverage self-check; not DUT functional coverage",
        ),
    ),
    description="Auxiliary capture=False coverage self-check group",
)

SELFTEST_INSTANCE = "virtualstorequeue.coverage.selftest"


def build_selftest_group():
    """Create the isolated capture=False self-check group."""
    return COVERAGE_SELFTEST.instantiate(SELFTEST_INSTANCE, capture=False)


def assert_selftest_group():
    """Sample both sentinel bins locally and verify the report counts."""
    group = build_selftest_group()
    group.sample({"sentinel": 0})
    group.sample({"sentinel": 1})
    report = group.report()
    point = next(item for item in report["points"] if item["name"] == "sentinel")
    counts = point["counts"]
    assert counts.get("zero") == 1, report
    assert counts.get("one") == 1, report
    assert report.get("collection_complete") is True, report
    return report
