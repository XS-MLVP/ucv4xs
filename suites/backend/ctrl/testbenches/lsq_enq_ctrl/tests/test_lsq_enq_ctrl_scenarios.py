"""Functional per-scenario tests for LsqEnqCtrl.

This file completes the traceability index started in stage 13.  Every active
verification-spec scenario that had no executable entry in
tests/test_basic_api.py now has a real pytest node here that drives the native
DUT through the transaction API, compares the same-edge observation with an
independent expected value, and closes its bounded completion/ledger
obligation.  The 22 active scenarios already implemented in
tests/test_basic_api.py are intentionally not duplicated here; they are mapped
to their existing node IDs in IMPLEMENTED_NODEIDS.

The expected values used here come from the independent model in model.py plus
the verification-spec invariants.  _Ref is a small register-level reference
that follows the delivered specification (in particular the one-edge
redirect-to-state establishment required by spec 10.3); it never reads the live
DUT.  Four scenarios that exercise the redirect-driven state window are
therefore expected to FAIL against this delivered RTL: S-RACC-WINDOW,
S-DCAN-STATE, S-REC-WINDOW and S-REC-RELEASE.  Those failures are preserved as
genuine DUT results and are recorded as S-STATE-LATENCY; the expected value is
not relaxed.

Deferred/gap scenarios and out-of-domain/na scenarios get no executable test.
They are listed in DEFERRED_GAP_SCENARIOS and OUT_OF_DOMAIN_SCENARIOS and in
the verification specification's section-15 mapping table, with their OPEN item
or responsibility boundary.

Collection of this file is registration evidence only.  A green node here is
directional scenario evidence for one real DUT invocation, not a coverage-bin
claim and not a full-regression result.  OPEN-RESET-01/02, OPEN-ACCEPT-01,
OPEN-RENAME-01, OPEN-SQFULL-01, OPEN-PAYLOAD-01, VERSION-MISMATCH-01 and
OPEN-VERIFY-01 remain open.
"""

import ast
import hashlib
import random
import sys
from pathlib import Path

import pytest

from suites.backend.ctrl.testbenches.lsq_enq_ctrl import model
import suites.backend.ctrl.testbenches.lsq_enq_ctrl.transactions as tx
from suites.backend.ctrl.testbenches.lsq_enq_ctrl.transactions import DispatchLane, RenameLane

FU_LOAD = 1 << tx.FU_LOAD_BIT
FU_STORE = 1 << tx.FU_STORE_BIT
FU_BOTH = FU_LOAD | FU_STORE

# ---------------------------------------------------------------------------
# Scenario registry (51 IDs from verification spec section 8)
# ---------------------------------------------------------------------------

ACTIVE_SCENARIOS = frozenset({
    # R-CLASSIFY
    "S-CLS-QUAD", "S-CLS-INVALID", "S-CLS-MIX", "S-CLS-CONTROL",
    # R-RENAME-PTR
    "S-RPTR-LQ-PREFIX", "S-RPTR-LQ-WRAP", "S-RPTR-SQ-PREFIX",
    "S-RPTR-SQ-WRAP", "S-RPTR-NOALLOC", "S-RPTR-SAMECYCLE",
    # R-RENAME-ACCEPT
    "S-RACC-WINDOW", "S-RACC-REDIRECTPTR", "S-RACC-NEARFULL",
    # R-DISPATCH-CANACCEPT
    "S-DCAN-BASE", "S-DCAN-LQ-FULL", "S-DCAN-STATE",
    "S-DCAN-REDIRECTUPDATE", "S-DCAN-PHASE",
    # R-DISPATCH-ENQ / R-ENQLSQ-FWD
    "S-ENQ-TRUTH", "S-ENQ-BLOCK", "S-ENQ-LANES", "S-ENQ-PHASE",
    "S-FWD-NEEDALLOC", "S-FWD-PAYLOAD", "S-FWD-HOLD",
    # R-TAIL-ADV
    "S-TAIL-COUNT", "S-TAIL-WRAP-LQ", "S-TAIL-WRAP-SQ", "S-TAIL-PRIORITY",
    # R-HEAD-ADV
    "S-HEAD-COUNT", "S-HEAD-WRAP", "S-HEAD-INDEP", "S-HEAD-PHASE",
    # R-REDIRECT-RECOVER
    "S-REC-PTR", "S-REC-WINDOW", "S-REC-RELEASE",
    # R-RESET
    "S-RESET-CLEAR", "S-RESET-NONZERO", "S-RESET-QUIET",
})

DEFERRED_GAP_SCENARIOS = frozenset({
    "S-RCAP-OVER",              # OPEN-RENAME-01
    "S-DCAN-SQ-FULL",           # OPEN-SQFULL-01
    "S-DCR-WINDOW",             # OPEN-ACCEPT-01
    "S-FWD-PAYLOAD-COMPLETE",   # OPEN-PAYLOAD-01
    "S-TAIL-FULL",              # OPEN-RENAME-01
    "S-RESET-FIRST",            # OPEN-RESET-02
    "S-RESET-REGOUT",           # OPEN-RESET-01
})

OUT_OF_DOMAIN_SCENARIOS = frozenset({
    "S-OOD-QUEUE",       # LQ/SQ storage and dequeue data selection
    "S-OOD-IQACCEPT",    # dispatch.iqAccept generation
    "S-OOD-FUTYPE",      # fuType bits other than [17:16]
    "S-NA-FAULT",        # no error/fault response port
    "S-OOD-X",           # X/Z is outside the legal known-value stimulus
})

ALL_SCENARIOS = ACTIVE_SCENARIOS | DEFERRED_GAP_SCENARIOS | OUT_OF_DOMAIN_SCENARIOS

# ---------------------------------------------------------------------------
# Active scenario -> real implementation (stage-12 nodes in test_basic_api.py)
# ---------------------------------------------------------------------------

BASIC_API = "tests/test_basic_api.py"

IMPLEMENTED_NODEIDS = {
    "S-CLS-QUAD": ("tests/test_basic_api.py::test_api_rename_classification_quad",),
    "S-CLS-INVALID": ("tests/test_basic_api.py::test_api_rename_invalid_lanes",),
    "S-CLS-MIX": ("tests/test_basic_api.py::test_api_rename_mixed_counts",),
    "S-TAIL-COUNT": ("tests/test_basic_api.py::test_api_rename_mixed_counts",),
    "S-RPTR-LQ-PREFIX": (
        "tests/test_basic_api.py::test_api_rename_lq_prefix_and_noalloc",),
    "S-RPTR-NOALLOC": (
        "tests/test_basic_api.py::test_api_rename_lq_prefix_and_noalloc",),
    "S-RPTR-LQ-WRAP": ("tests/test_basic_api.py::test_api_rename_lq_wrap",),
    "S-TAIL-WRAP-LQ": ("tests/test_basic_api.py::test_api_rename_lq_wrap",),
    "S-RPTR-SQ-PREFIX": (
        "tests/test_basic_api.py::test_api_rename_sq_prefix_and_wrap",),
    "S-RPTR-SQ-WRAP": (
        "tests/test_basic_api.py::test_api_rename_sq_prefix_and_wrap",),
    "S-TAIL-WRAP-SQ": (
        "tests/test_basic_api.py::test_api_rename_sq_prefix_and_wrap",),
    # Stage 12 executed the redirectPtr same-cycle slice; the separate
    # redirect-freeze slice remains an open completion obligation (spec 14.4).
    "S-RPTR-SAMECYCLE": (
        "tests/test_basic_api.py::test_api_rename_samecycle_override",),
    "S-RACC-REDIRECTPTR": (
        "tests/test_basic_api.py::test_api_rename_samecycle_override",
        "tests/test_basic_api.py::test_api_redirectptr_override_and_pulse",
    ),
    "S-DCAN-BASE": (
        "tests/test_basic_api.py::test_api_dispatch_acceptance_and_forwarded_identity",
        "tests/test_basic_api.py::test_api_dispatch_truth_table",
    ),
    "S-ENQ-TRUTH": (
        "tests/test_basic_api.py::test_api_dispatch_acceptance_and_forwarded_identity",
        "tests/test_basic_api.py::test_api_dispatch_truth_table",
    ),
    "S-ENQ-BLOCK": (
        "tests/test_basic_api.py::test_api_dispatch_blocking_and_lanes",),
    "S-ENQ-LANES": (
        "tests/test_basic_api.py::test_api_dispatch_blocking_and_lanes",),
    "S-FWD-NEEDALLOC": (
        "tests/test_basic_api.py::test_api_forwarded_needalloc_and_payload",),
    "S-FWD-PAYLOAD": (
        "tests/test_basic_api.py::test_api_dispatch_acceptance_and_forwarded_identity",
        "tests/test_basic_api.py::test_api_forwarded_needalloc_and_payload",
    ),
    "S-HEAD-COUNT": ("tests/test_basic_api.py::test_api_head_phase_and_count",),
    "S-HEAD-PHASE": ("tests/test_basic_api.py::test_api_head_phase_and_count",),
    "S-REC-PTR": (
        "tests/test_basic_api.py::test_api_redirectptr_override_and_pulse",),
}

# ---------------------------------------------------------------------------
# Active scenario -> implemented node in this file (stage 14.1)
# ---------------------------------------------------------------------------

SCENARIO_NODEIDS = {
    "S-CLS-CONTROL": (
        "tests/test_scenarios.py::test_template_classification_control",),
    "S-RACC-WINDOW": (
        "tests/test_scenarios.py::test_template_rename_canaccept_window",),
    "S-RACC-NEARFULL": (
        "tests/test_scenarios.py::test_template_rename_canaccept_nearfull",),
    "S-DCAN-LQ-FULL": (
        "tests/test_scenarios.py::test_template_dispatch_canaccept_lq_full",),
    "S-DCAN-STATE": (
        "tests/test_scenarios.py::test_template_dispatch_canaccept_state",),
    "S-DCAN-REDIRECTUPDATE": (
        "tests/test_scenarios.py::test_template_dispatch_canaccept_redirect_update",),
    "S-DCAN-PHASE": (
        "tests/test_scenarios.py::test_template_dispatch_canaccept_phase",),
    "S-ENQ-PHASE": (
        "tests/test_scenarios.py::test_template_dispatch_enq_phase",),
    "S-FWD-HOLD": (
        "tests/test_scenarios.py::test_template_forwarded_hold",),
    "S-TAIL-PRIORITY": (
        "tests/test_scenarios.py::test_template_tail_priority",),
    "S-HEAD-WRAP": (
        "tests/test_scenarios.py::test_template_head_wrap",),
    "S-HEAD-INDEP": (
        "tests/test_scenarios.py::test_template_head_independence",),
    "S-REC-WINDOW": (
        "tests/test_scenarios.py::test_template_recovery_window",),
    "S-REC-RELEASE": (
        "tests/test_scenarios.py::test_template_recovery_release",),
    "S-RESET-CLEAR": (
        "tests/test_scenarios.py::test_template_reset_clear",),
    "S-RESET-NONZERO": (
        "tests/test_scenarios.py::test_template_reset_nonzero",),
    "S-RESET-QUIET": (
        "tests/test_scenarios.py::test_template_reset_quiet",),
}


# ---------------------------------------------------------------------------
# Registration self-check (not a functional scenario and not DUT evidence)
# ---------------------------------------------------------------------------


@pytest.mark.selftest
def test_scenario_registry_matches_verification_spec():
    """Registration/traceability self-check; never DUT functional credit.

    Confirms the local registry covers exactly the 51 declared scenario IDs,
    splits them into 39 active / 7 deferred-gap / 5 out-of-domain-na, gives
    every active scenario exactly one entry location, and that every node in
    this file really carries its declared scenario marker.  It also
    cross-checks the stage-12 node IDs against the scenario markers in
    test_basic_api.py and confirms that no unimplemented placeholder body
    remains in this file.
    """
    assert len(ALL_SCENARIOS) == 51, sorted(ALL_SCENARIOS)
    assert len(ACTIVE_SCENARIOS) == 39
    assert len(DEFERRED_GAP_SCENARIOS) == 7
    assert len(OUT_OF_DOMAIN_SCENARIOS) == 5
    assert not (ACTIVE_SCENARIOS & DEFERRED_GAP_SCENARIOS)
    assert not (ACTIVE_SCENARIOS & OUT_OF_DOMAIN_SCENARIOS)
    assert not (DEFERRED_GAP_SCENARIOS & OUT_OF_DOMAIN_SCENARIOS)

    implemented = set(IMPLEMENTED_NODEIDS)
    scenario_nodes = set(SCENARIO_NODEIDS)
    assert implemented | scenario_nodes == ACTIVE_SCENARIOS
    assert not (implemented & scenario_nodes), "a scenario must have one entry location"
    assert len(implemented) == 22
    assert len(scenario_nodes) == 17
    assert len(implemented) + len(scenario_nodes) == 39

    module = sys.modules[__name__]
    for scenario, nodeids in SCENARIO_NODEIDS.items():
        assert len(nodeids) == 1
        function_name = nodeids[0].rsplit("::", 1)[1]
        function = getattr(module, function_name)
        marks = {
            mark.args[0]
            for mark in getattr(function, "pytestmark", ())
            if mark.name == "scenario" and mark.args
        }
        assert marks == {scenario}, (scenario, marks)

    basic_api = Path(__file__).with_name("test_basic_api.py")
    assert basic_api.is_file(), basic_api
    tree = ast.parse(basic_api.read_text(encoding="utf-8"))
    observed = {}
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in node.decorator_list:
            if not isinstance(decorator, ast.Call):
                continue
            target = decorator.func
            if not (isinstance(target, ast.Attribute)
                    and target.attr == "scenario"
                    and isinstance(target.value, ast.Attribute)
                    and target.value.attr == "mark"
                    and isinstance(target.value.value, ast.Name)
                    and target.value.value.id == "pytest"):
                continue
            for argument in decorator.args:
                if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                    observed.setdefault(argument.value, set()).add(node.name)

    for scenario, nodeids in IMPLEMENTED_NODEIDS.items():
        expected_functions = {nodeid.rsplit("::", 1)[1] for nodeid in nodeids}
        assert expected_functions <= observed.get(scenario, set()), (
            scenario, expected_functions, observed.get(scenario, set()))

    source = Path(__file__).read_text(encoding="utf-8")
    placeholder = "assert False, " + '"Not implemented"'
    assert placeholder not in source, "an unimplemented placeholder body survived"


# ---------------------------------------------------------------------------
# Shared helpers: legal stimulus builders, independent reference, comparison
# ---------------------------------------------------------------------------


def _idle_rename():
    return [RenameLane() for _ in range(tx.LANES)]


def _alloc_rename(loads=0, stores=0):
    """Return a complete legal Rename request with prefix load/store lanes."""
    if loads < 0 or stores < 0 or loads + stores > tx.LANES:
        raise ValueError("invalid rename allocation counts")
    lanes = _idle_rename()
    for index in range(loads):
        lanes[index] = RenameLane(valid=1, fu_type=FU_LOAD)
    for index in range(stores):
        lanes[loads + index] = RenameLane(valid=1, fu_type=FU_STORE)
    return tuple(lanes)


def _dispatch_lane(**overrides):
    base = {
        "valid": 0,
        "rob_idx_flag": 0,
        "rob_idx_value": 0,
        "rob_idx_is_former": 0,
        "sq_idx_first_flag": 0,
        "sq_idx_second_flag": 0,
        "sq_idx_value": 0,
        "lq_idx_flag": 0,
        "lq_idx_value": 0,
        "iq_accept": 0,
        "need_alloc": 0,
    }
    base.update(overrides)
    return DispatchLane(**base)


def _dispatch_lanes(*lanes):
    if len(lanes) > tx.LANES:
        raise ValueError("too many dispatch lanes")
    result = [DispatchLane() for _ in range(tx.LANES)]
    for index, lane in enumerate(lanes):
        result[index] = lane
    return tuple(result)


def _note(mismatches, label, field, expected, actual):
    if expected != actual:
        mismatches.append(
            "%s %s: expected %r observed %r" % (label, field, expected, actual))


class _Ref:
    """Independent register reference from the delivered specification.

    It models the same sampling phase as the environment (registers written by
    the previous drive plus combinational outputs of the current drive) but its
    state semantics are the verification-spec one-edge redirect establishment
    required by spec 10.3, not the RTL internal register chain.  It never reads
    an observed DUT value.
    """

    def __init__(self):
        self.tail_lq = tx.LqPtr(0, 0)
        self.tail_sq = tx.SqPtr(0, 0, 0)
        self.head_lq = tx.LqPtr(0, 0)
        self.head_sq = tx.SqPtr(0, 0, 0)
        self.state = 0
        self.recover_stall = 0
        self.dispatch_can_accept = 1
        self.lq_deq = 0
        self.sq_deq = 0
        self.enq_valid = [0] * tx.LANES
        self.enq_payload = [tx.DispatchLane().payload() for _ in range(tx.LANES)]
        self.need_alloc = [0] * tx.LANES

    def preview(self, drive):
        return model.preview(self.tail_lq, self.tail_sq, drive.rename)

    def can_accept(self):
        return 1 - self.state

    def head(self):
        return tx.LanePtrs(lq=self.head_lq, sq=self.head_sq)

    def lq_occupancy(self):
        return (self.tail_lq.state - self.head_lq.state) % (2 * tx.LQ_RING)

    def lq_nonfull(self):
        return self.lq_occupancy() < tx.LQ_RING

    def advance(self, drive):
        accepted = [
            model.do_enq(lane, drive.redirect, self.recover_stall)
            for lane in drive.dispatch
        ]
        next_can_accept = int(
            self.lq_nonfull()
            and not self.state
            and not model.redirect_update(drive)
        )
        next_recover = int(bool(self.state) or bool(model.redirect_update(drive)))
        next_state = int(
            bool(drive.redirect)
            or (bool(self.state)
                and bool(drive.lq_recover_stall or drive.sq_recover_stall))
        )

        self.tail_lq, self.tail_sq = model.tail_after(
            self.tail_lq, self.tail_sq, drive)
        next_head = model.head_after(
            self.head_lq, self.head_sq, self.lq_deq, self.sq_deq)
        self.head_lq, self.head_sq = next_head.lq, next_head.sq
        self.lq_deq = drive.lq_deq_count
        self.sq_deq = drive.sq_deq_count

        for lane in range(tx.LANES):
            self.enq_valid[lane] = int(accepted[lane])
            self.need_alloc[lane] = int(drive.dispatch[lane].need_alloc)
            if accepted[lane]:
                self.enq_payload[lane] = drive.dispatch[lane].payload()

        self.state = next_state
        self.recover_stall = next_recover
        self.dispatch_can_accept = next_can_accept


async def _drive(env, ref, drive, checks, mismatches, label):
    """Drive one checked cycle, compare selected fields, then advance _Ref.

    Only the fields named in checks are compared.  A scenario that does not
    claim an output must not use it to replace the claimed observation.
    """
    snapshot = await env.step(drive)
    for field in checks:
        if field == "can_accept":
            _note(mismatches, label, "rename.canAccept",
                  ref.can_accept(), snapshot.can_accept)
        elif field == "dispatch_can_accept":
            _note(mismatches, label, "dispatch.canAccept",
                  ref.dispatch_can_accept, snapshot.dispatch_can_accept)
        elif field == "recover_stall":
            _note(mismatches, label, "dispatch.recoverStall",
                  ref.recover_stall, snapshot.dispatch_recover_stall)
        elif field == "rename":
            expected_preview = ref.preview(drive)
            for lane in range(tx.LANES):
                _note(mismatches, label, "rename lane %d" % lane,
                      expected_preview[lane], snapshot.rename[lane])
        elif field == "to_dispatch":
            _note(mismatches, label, "toDispatch.headPtr",
                  ref.head(), snapshot.to_dispatch)
        elif field == "enq":
            for lane in range(tx.LANES):
                _note(mismatches, label, "enq valid lane %d" % lane,
                      int(ref.enq_valid[lane]), snapshot.enq[lane].valid)
        elif field == "enq_payload":
            for lane in range(tx.LANES):
                if ref.enq_valid[lane]:
                    _note(mismatches, label, "enq payload lane %d" % lane,
                          ref.enq_payload[lane], snapshot.enq_payload(lane))
        elif field == "need_alloc":
            for lane in range(tx.LANES):
                _note(mismatches, label, "enq needAlloc lane %d" % lane,
                      int(ref.need_alloc[lane]), snapshot.enq[lane].need_alloc)
        else:
            raise ValueError("unknown comparison field: %r" % (field,))
    ref.advance(drive)
    return snapshot


def _assert_clean(mismatches, label):
    assert not mismatches, (
        label + " observed " + str(len(mismatches)) + " mismatch(es):"
        + chr(10) + chr(10).join(mismatches[:16]))


def _chunks(total, maximum):
    total = int(total)
    if total < 0:
        raise ValueError("negative deq total")
    result = []
    while total > maximum:
        result.append(maximum)
        total -= maximum
    result.append(total)
    return result


async def _advance_head(env, ref, total_lq, total_sq, mismatches, label):
    """Drive legal deq chunks, then flush the two-edge registered phase."""
    lq_chunks = _chunks(total_lq, 15)
    sq_chunks = _chunks(total_sq, 3)
    cycles = max(len(lq_chunks), len(sq_chunks))
    for index in range(cycles):
        lq = lq_chunks[index] if index < len(lq_chunks) else 0
        sq = sq_chunks[index] if index < len(sq_chunks) else 0
        drive = tx.CycleDrive(
            lq_deq_valid=int(bool(lq)), lq_deq_bits=lq,
            sq_deq_valid=int(bool(sq)), sq_deq_bits=sq)
        await _drive(env, ref, drive, ("to_dispatch",), mismatches,
                     label + " deq %d" % index)
    snapshots = []
    for index in range(2):
        snapshots.append(await _drive(
            env, ref, tx.CycleDrive(), ("to_dispatch",), mismatches,
            label + " flush %d" % index))
    return snapshots


def _check_reset_outputs(snapshot, label, mismatches):
    """Compare every exported field that ORC-RESET promises to clear."""
    _note(mismatches, label, "toDispatch.lq",
          tx.LqPtr(0, 0), snapshot.to_dispatch.lq)
    _note(mismatches, label, "toDispatch.sq",
          tx.SqPtr(0, 0, 0), snapshot.to_dispatch.sq)
    _note(mismatches, label, "rename.canAccept", 1, snapshot.can_accept)
    for lane in range(tx.LANES):
        _note(mismatches, label, "lane %d start.lq" % lane,
              tx.LqPtr(0, 0), snapshot.rename[lane].start.lq)
        _note(mismatches, label, "lane %d start.sq" % lane,
              tx.SqPtr(0, 0, 0), snapshot.rename[lane].start.sq)
        _note(mismatches, label, "lane %d end.lq" % lane,
              tx.LqPtr(0, 0), snapshot.rename[lane].end.lq)
        _note(mismatches, label, "lane %d end.sq" % lane,
              tx.SqPtr(0, 0, 0), snapshot.rename[lane].end.sq)


# ---------------------------------------------------------------------------
# 17 implemented active-scenario bodies
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-CLS-CONTROL")
async def test_template_classification_control(lsq_enq_ctrl__env):
    """S-CLS-CONTROL (R-CLASSIFY): same-cycle classification is not masked by controls.

    Legal stimulus:
        Drive the same legal 8-lane Rename request as S-CLS-QUAD (known
        fuType[17:16] = 00/10/01/11, at least one 11 lane) and, on separate
        cycles, assert redirect=1, lq.redirect_ptr.valid=1 (flag=0,value=5) and
        sq.redirect_ptr.valid=1 (first=0,second=1,value=9) in the same cycle as
        the request.  Every other control stays low and the pre-tail is the
        model-tracked value.

    Independent expected:
        model.preview(old_lq_tail, old_sq_tail, lanes) equals the same-cycle
        8-lane start/end preview even when a control is high: classification is
        combinational and is not gated by redirect/redirectPtr.  On the next
        edge lane0 start equals the redirectPtr field (override) or the old
        tail (redirect freeze), never old-tail plus the allocation count.
        Oracle: ORC-CLASS + ORC-TAIL (model.preview / model.tail_after).

    Completion:
        Compare all eight lanes on every controlled cycle and lane0 LQ/SQ on
        the settled cycle for every control class.  Drain one idle edge, then
        env.finish() must report accepted == forwarded == 0 and drained.
    """
    env = lsq_enq_ctrl__env
    await env.reset()
    ref = _Ref()
    mismatches = []

    lanes = _idle_rename()
    lanes[0] = RenameLane(valid=1, fu_type=0)
    lanes[1] = RenameLane(valid=1, fu_type=FU_LOAD)
    lanes[2] = RenameLane(valid=1, fu_type=FU_STORE)
    lanes[3] = RenameLane(valid=1, fu_type=FU_BOTH)
    lanes[4] = RenameLane(valid=1, fu_type=FU_LOAD)
    lanes[5] = RenameLane(valid=1, fu_type=FU_STORE)
    lanes[6] = RenameLane(valid=1, fu_type=FU_BOTH)
    lanes[7] = RenameLane(valid=1, fu_type=0)
    lanes = tuple(lanes)

    await _drive(env, ref, tx.CycleDrive(), ("rename", "can_accept"),
                 mismatches, "cls baseline")

    controls = (
        ("lq redirectPtr",
         {"lq_redirect_ptr": tx.RedirectPtrLq(valid=1, flag=0, value=5)}),
        ("sq redirectPtr",
         {"sq_redirect_ptr": tx.RedirectPtrSq(
             valid=1, first_flag=0, second_flag=1, value=9)}),
        ("redirect only", {"redirect": 1}),
    )
    for label, control in controls:
        await _drive(env, ref, tx.CycleDrive(), ("rename", "can_accept"),
                     mismatches, label + " pre")
        pre_lq, pre_sq = ref.tail_lq, ref.tail_sq
        drive = tx.CycleDrive(rename=lanes, **control)
        controlled = await _drive(env, ref, drive, ("rename", "can_accept"),
                                  mismatches, label + " controlled")
        assert controlled.can_accept == 1
        expected_lq, expected_sq = model.tail_after(pre_lq, pre_sq, drive)
        if label == "redirect only":
            settled_checks = ("rename",)
        else:
            settled_checks = ("rename", "can_accept")
        settled = await _drive(env, ref, tx.CycleDrive(), settled_checks,
                               mismatches, label + " settled")
        assert settled.rename[0].start.lq == expected_lq
        assert settled.rename[0].start.sq == expected_sq
        if label == "lq redirectPtr":
            assert expected_lq == tx.LqPtr(0, 5)
        elif label == "sq redirectPtr":
            assert expected_sq == tx.SqPtr(0, 1, 9)
        else:
            assert expected_lq == pre_lq and expected_sq == pre_sq

    _assert_clean(mismatches, "S-CLS-CONTROL")
    await env.idle(1)
    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0
    assert report["drained"] is True


@pytest.mark.scenario("S-RACC-WINDOW")
async def test_template_rename_canaccept_window(lsq_enq_ctrl__env):
    """S-RACC-WINDOW (R-RENAME-ACCEPT): redirect state window on rename.canAccept.

    Legal stimulus:
        After env.reset(), hold redirect=0 for at least one edge.  Raise
        redirect=1 for one cycle while keeping a legal Rename request offered.
        Then apply lq.recover_stall/sq.recover_stall combinations lq=1/sq=0,
        lq=1/sq=1, lq=0/sq=1 and lq=0/sq=0, each for at least one cycle.  No
        redirectPtr is asserted in this scenario.

    Independent expected:
        At the redirect cycle canAccept is still 1 because state is 0; after the
        next edge state=1 and canAccept=0.  canAccept stays 0 while either
        recoverStall is high, and returns to 1 only after both are low and one
        further edge clears state.  Oracle: ORC-STATE (model.state_after), using
        the confirmed one-edge establishment model.  Verification spec 10.3
        keeps the possible extra register stage as a design-review risk rather
        than an expected-value change.

    Completion:
        Record and compare canAccept on every cycle of establish/hold/release;
        keep the Rename request valid for the whole window; confirm no
        dispatch/enq acceptance arises from this Rename traffic; drain and
        env.finish().
    """
    env = lsq_enq_ctrl__env
    await env.reset()
    ref = _Ref()
    mismatches = []
    lanes = _alloc_rename(1, 0)

    baseline = await _drive(env, ref, tx.CycleDrive(rename=lanes),
                            ("can_accept",), mismatches, "racc baseline")
    window = (
        ("redirect", tx.CycleDrive(rename=lanes, redirect=1)),
        ("lq only", tx.CycleDrive(rename=lanes, lq_recover_stall=1)),
        ("both high", tx.CycleDrive(
            rename=lanes, lq_recover_stall=1, sq_recover_stall=1)),
        ("sq only", tx.CycleDrive(rename=lanes, sq_recover_stall=1)),
        ("both low", tx.CycleDrive(rename=lanes)),
        ("release 1", tx.CycleDrive(rename=lanes)),
        ("release 2", tx.CycleDrive(rename=lanes)),
    )
    observed = [baseline.can_accept]
    for label, drive in window:
        snapshot = await _drive(env, ref, drive, ("can_accept",),
                                mismatches, "racc " + label)
        observed.append(snapshot.can_accept)

    expected = [1, 1, 0, 0, 0, 0, 1, 1]
    assert observed == expected, observed
    _assert_clean(mismatches, "S-RACC-WINDOW")


@pytest.mark.scenario("S-RACC-NEARFULL")
async def test_template_rename_canaccept_nearfull(lsq_enq_ctrl__env):
    """S-RACC-NEARFULL (R-RENAME-ACCEPT): near-full LQ does not gate canAccept.

    Legal stimulus:
        Build a legal LQ occupancy of 119 entries (head 0, tail flag=0,
        value=119) with the legal redirectPtr pointer-establishment path, keep
        SQ at a legal low occupancy, state=0 and redirect/redirectPtr low.
        Offer a legal Rename request whose fuType has no load/store bit, so it
        cannot make a 120th-entry allocation.

    Independent expected:
        rename.canAccept remains 1 on the near-full cycle and the following
        cycle; R-RENAME-ACCEPT is canAccept = ~state and does not inspect LQ/SQ
        capacity.  This scenario does not compare dispatch.canAccept and does
        not construct an over-capacity submission.  Oracle: ORC-STATE; capacity
        preconditions remain the Rename/environment obligation (OPEN-RENAME-01).

    Completion:
        Compare canAccept on the near-full and next cycles, confirm the queue
        stayed inside the legal 120-entry history, and drain/finish with no enq
        obligation.
    """
    env = lsq_enq_ctrl__env
    await env.reset()
    ref = _Ref()
    mismatches = []

    await _drive(env, ref, tx.CycleDrive(), ("rename", "can_accept"),
                 mismatches, "nearfull baseline")
    await _drive(
        env, ref,
        tx.CycleDrive(lq_redirect_ptr=tx.RedirectPtrLq(
            valid=1, flag=0, value=119)),
        ("rename",), mismatches, "nearfull set tail")
    settled = await _drive(env, ref, tx.CycleDrive(),
                           ("rename", "can_accept"), mismatches,
                           "nearfull settled")
    assert settled.rename[0].start.lq == tx.LqPtr(0, 119)
    assert ref.lq_occupancy() == 119

    lanes = tuple(RenameLane(valid=1, fu_type=0) for _ in range(tx.LANES))
    offer = await _drive(env, ref, tx.CycleDrive(rename=lanes),
                         ("rename", "can_accept"), mismatches,
                         "nearfull offer")
    assert offer.can_accept == 1
    assert offer.rename[0].start.lq == tx.LqPtr(0, 119)
    after = await _drive(env, ref, tx.CycleDrive(),
                         ("rename", "can_accept"), mismatches,
                         "nearfull next")
    assert after.can_accept == 1
    assert after.rename[0].start.lq == tx.LqPtr(0, 119)
    assert ref.tail_lq == tx.LqPtr(0, 119)
    assert ref.lq_occupancy() == 119

    _assert_clean(mismatches, "S-RACC-NEARFULL")
    await env.idle(1)
    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0
    assert report["drained"] is True


@pytest.mark.scenario("S-DCAN-LQ-FULL")
async def test_template_dispatch_canaccept_lq_full(lsq_enq_ctrl__env):
    """S-DCAN-LQ-FULL (R-DISPATCH-CANACCEPT): LQ occupancy 118/119/120 boundary.

    Legal stimulus:
        Use the legal redirectPtr pointer path to establish LQ occupancy 118,
        then 119, then 120; stop allocating at 120.  Release one entry with
        lq.deq (valid=1, bits=1) and stop.  SQ stays at a legal low occupancy,
        state=0 and redirect is never asserted.

    Independent expected:
        dispatch.canAccept is 1 on the edge after a stable occupancy of 118 or
        119, 0 on the edge after occupancy 120, and 1 again after the deq
        reaches the head (two-edge deq phase) and occupancy returns to 119.
        Oracle: ORC-CAN with LQ occupancy < 120 derived from PARAM-01 and the
        head/tail model; the RTL comparison is never read as the oracle.

    Completion:
        Hold each occupancy stable for at least one cycle before comparing,
        align the deq result by two edges, and compare canAccept at every state.
        Drain/finish the enq ledger.
    """
    env = lsq_enq_ctrl__env
    await env.reset()
    ref = _Ref()
    mismatches = []

    await _drive(env, ref, tx.CycleDrive(), ("dispatch_can_accept",),
                 mismatches, "lqfull baseline")
    await _drive(
        env, ref,
        tx.CycleDrive(lq_redirect_ptr=tx.RedirectPtrLq(
            valid=1, flag=0, value=118)),
        ("dispatch_can_accept",), mismatches, "lqfull 118 set")
    await _drive(env, ref, tx.CycleDrive(), ("dispatch_can_accept",),
                 mismatches, "lqfull 118 pulse")
    stable_118 = await _drive(env, ref, tx.CycleDrive(),
                              ("dispatch_can_accept",), mismatches,
                              "lqfull 118 stable")
    assert stable_118.dispatch_can_accept == 1
    assert ref.lq_occupancy() == 118

    await _drive(
        env, ref,
        tx.CycleDrive(lq_redirect_ptr=tx.RedirectPtrLq(
            valid=1, flag=0, value=119)),
        ("dispatch_can_accept",), mismatches, "lqfull 119 set")
    await _drive(env, ref, tx.CycleDrive(), ("dispatch_can_accept",),
                 mismatches, "lqfull 119 pulse")
    stable_119 = await _drive(env, ref, tx.CycleDrive(),
                              ("dispatch_can_accept",), mismatches,
                              "lqfull 119 stable")
    assert stable_119.dispatch_can_accept == 1
    assert ref.lq_occupancy() == 119

    await _drive(
        env, ref,
        tx.CycleDrive(lq_redirect_ptr=tx.RedirectPtrLq(
            valid=1, flag=1, value=0)),
        ("dispatch_can_accept",), mismatches, "lqfull 120 set")
    await _drive(env, ref, tx.CycleDrive(), ("dispatch_can_accept",),
                 mismatches, "lqfull 120 pulse")
    stable_120 = await _drive(env, ref, tx.CycleDrive(),
                              ("dispatch_can_accept",), mismatches,
                              "lqfull 120 stable")
    assert stable_120.dispatch_can_accept == 0
    assert ref.lq_occupancy() == 120

    await _drive(env, ref, tx.CycleDrive(
        lq_deq_valid=1, lq_deq_bits=1), ("dispatch_can_accept",),
        mismatches, "lqfull deq")
    await _drive(env, ref, tx.CycleDrive(), ("dispatch_can_accept",),
                 mismatches, "lqfull deq flush 1")
    await _drive(env, ref, tx.CycleDrive(), ("dispatch_can_accept",),
                 mismatches, "lqfull deq flush 2")
    released = await _drive(env, ref, tx.CycleDrive(),
                            ("dispatch_can_accept",), mismatches,
                            "lqfull deq flush 3")
    assert released.dispatch_can_accept == 1
    assert ref.lq_occupancy() == 119

    _assert_clean(mismatches, "S-DCAN-LQ-FULL")
    await env.idle(1)
    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0
    assert report["drained"] is True


@pytest.mark.scenario("S-DCAN-STATE")
async def test_template_dispatch_canaccept_state(lsq_enq_ctrl__env):
    """S-DCAN-STATE (R-DISPATCH-CANACCEPT): registered canAccept around state.

    Legal stimulus:
        Start non-full with no redirectPtr.  At cycle N raise redirect=1, then
        hold recoverStall high, then release both recoverStall inputs at cycle
        M.  A legal but IQ-rejected Dispatch request is present so readiness is
        sampled while the enq ledger stays empty.

    Independent expected:
        dispatch.canAccept is the registered previous-cycle condition.  After
        state is established, the next cycle canAccept=0; while state=1 it
        stays 0; after both recoverStall are low and one edge clears state, the
        next cycle canAccept=1.  The same-cycle state value is never
        substituted.  Oracle: ORC-CAN + ORC-STATE (model.state_after).

    Completion:
        Compare canAccept per cycle for establishment and release, covering a
        single-recoverStall release and a both-low release.  Drain/finish.
    """
    env = lsq_enq_ctrl__env
    await env.reset()
    ref = _Ref()
    mismatches = []
    request = _dispatch_lanes(
        _dispatch_lane(valid=1, iq_accept=0, need_alloc=1))

    layout = (
        ("base", tx.CycleDrive(dispatch=request)),
        ("base2", tx.CycleDrive(dispatch=request)),
        ("redirect", tx.CycleDrive(dispatch=request, redirect=1)),
        ("both recover", tx.CycleDrive(
            dispatch=request, lq_recover_stall=1, sq_recover_stall=1)),
        ("single recover", tx.CycleDrive(
            dispatch=request, lq_recover_stall=1)),
        ("both low", tx.CycleDrive(dispatch=request)),
        ("post 1", tx.CycleDrive(dispatch=request)),
        ("post 2", tx.CycleDrive(dispatch=request)),
    )
    observed = []
    for label, drive in layout:
        snapshot = await _drive(env, ref, drive, ("dispatch_can_accept",),
                                mismatches, "dcan state " + label)
        observed.append(snapshot.dispatch_can_accept)

    expected = [1, 1, 1, 1, 0, 0, 0, 1]
    assert observed == expected, observed
    _assert_clean(mismatches, "S-DCAN-STATE")



@pytest.mark.scenario("S-DCAN-REDIRECTUPDATE")
async def test_template_dispatch_canaccept_redirect_update(lsq_enq_ctrl__env):
    """S-DCAN-REDIRECTUPDATE (R-DISPATCH-CANACCEPT): one-cycle redirectUpdate effect.

    Legal stimulus:
        Non-full queue, state=0.  At cycle N assert exactly one of lq-only,
        sq-only or both redirectPtr valid for one cycle and deassert it at N+1.
        redirect is never asserted.

    Independent expected:
        N has redirectUpdate=1, so N+1 dispatch.canAccept=0; N+2 returns to 1
        because state is still 0 and the queue is non-full.  The low pulse is
        exactly one cycle wide and is not the persistent redirect window.
        Oracle: ORC-CAN + ORC-REC (model.redirect_update /
        recover_stall_after).

    Completion:
        Compare the cycle before N, N, N+1 and N+2 for lq-only, sq-only and
        both redirectPtr; confirm the single-cycle low width.  Drain/finish.
    """
    env = lsq_enq_ctrl__env
    await env.reset()
    ref = _Ref()
    mismatches = []

    classes = (
        ("lq only", tx.CycleDrive(
            lq_redirect_ptr=tx.RedirectPtrLq(valid=1, flag=0, value=3))),
        ("sq only", tx.CycleDrive(
            sq_redirect_ptr=tx.RedirectPtrSq(
                valid=1, first_flag=0, second_flag=0, value=4))),
        ("both", tx.CycleDrive(
            lq_redirect_ptr=tx.RedirectPtrLq(valid=1, flag=0, value=5),
            sq_redirect_ptr=tx.RedirectPtrSq(
                valid=1, first_flag=0, second_flag=0, value=6))),
    )
    for label, drive in classes:
        before = await _drive(env, ref, tx.CycleDrive(),
                              ("dispatch_can_accept",), mismatches,
                              "dcanru " + label + " before")
        at_n = await _drive(env, ref, drive, ("dispatch_can_accept",),
                            mismatches, "dcanru " + label + " N")
        at_low = await _drive(env, ref, tx.CycleDrive(),
                              ("dispatch_can_accept",), mismatches,
                              "dcanru " + label + " N+1")
        at_back = await _drive(env, ref, tx.CycleDrive(),
                               ("dispatch_can_accept",), mismatches,
                               "dcanru " + label + " N+2")
        width = [before.dispatch_can_accept, at_n.dispatch_can_accept,
                 at_low.dispatch_can_accept, at_back.dispatch_can_accept]
        assert width == [1, 1, 0, 1], (label, width)

    _assert_clean(mismatches, "S-DCAN-REDIRECTUPDATE")
    await env.idle(1)
    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0
    assert report["drained"] is True


@pytest.mark.scenario("S-DCAN-PHASE")
async def test_template_dispatch_canaccept_phase(lsq_enq_ctrl__env):
    """S-DCAN-PHASE (R-DISPATCH-CANACCEPT): condition changes by one registered edge.

    Legal stimulus:
        First use a one-cycle redirectPtr to change redirectUpdate.  Then
        establish LQ occupancy 119 and, at cycle N, drive one legal load lane so
        occupancy becomes 120 (legal full; stop allocating).  Hold N+1.

    Independent expected:
        The N-cycle condition is visible at N+1: N+1 canAccept is still 1 and
        N+2 becomes 0 for the occupancy change.  The redirectUpdate condition
        appears one cycle later as a one-cycle low pulse; never expect a
        same-cycle combinational update.  Oracle: ORC-CAN register-phase model.

    Completion:
        Compare N, N+1 and N+2 for both condition types and record that the
        output is not same-cycle.  Drain/finish.
    """
    env = lsq_enq_ctrl__env
    await env.reset()
    ref = _Ref()
    mismatches = []

    # redirectUpdate condition.
    pre = await _drive(env, ref, tx.CycleDrive(), ("dispatch_can_accept",),
                       mismatches, "dcan phase pre")
    at_n = await _drive(
        env, ref,
        tx.CycleDrive(lq_redirect_ptr=tx.RedirectPtrLq(
            valid=1, flag=0, value=7)),
        ("dispatch_can_accept",), mismatches, "dcan phase ptr N")
    at_low = await _drive(env, ref, tx.CycleDrive(),
                          ("dispatch_can_accept",), mismatches,
                          "dcan phase ptr N+1")
    at_back = await _drive(env, ref, tx.CycleDrive(),
                           ("dispatch_can_accept",), mismatches,
                           "dcan phase ptr N+2")
    pulse = [pre.dispatch_can_accept, at_n.dispatch_can_accept,
             at_low.dispatch_can_accept, at_back.dispatch_can_accept]
    assert pulse == [1, 1, 0, 1], pulse

    # LQ occupancy 119 -> 120 condition.
    await _drive(
        env, ref,
        tx.CycleDrive(lq_redirect_ptr=tx.RedirectPtrLq(
            valid=1, flag=0, value=119)),
        ("dispatch_can_accept",), mismatches, "dcan phase full set")
    await _drive(env, ref, tx.CycleDrive(), ("dispatch_can_accept",),
                 mismatches, "dcan phase full pulse")
    stable = await _drive(env, ref, tx.CycleDrive(),
                          ("dispatch_can_accept",), mismatches,
                          "dcan phase full stable")
    assert stable.dispatch_can_accept == 1
    assert ref.lq_occupancy() == 119

    filled = await _drive(env, ref, tx.CycleDrive(rename=_alloc_rename(1, 0)),
                          ("dispatch_can_accept",), mismatches,
                          "dcan phase full N")
    filled_next = await _drive(env, ref, tx.CycleDrive(),
                               ("dispatch_can_accept",), mismatches,
                               "dcan phase full N+1")
    filled_last = await _drive(env, ref, tx.CycleDrive(),
                               ("dispatch_can_accept",), mismatches,
                               "dcan phase full N+2")
    assert [
        filled.dispatch_can_accept,
        filled_next.dispatch_can_accept,
        filled_last.dispatch_can_accept,
    ] == [1, 1, 0]
    assert ref.lq_occupancy() == 120

    _assert_clean(mismatches, "S-DCAN-PHASE")
    await env.idle(1)
    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0
    assert report["drained"] is True


@pytest.mark.scenario("S-ENQ-PHASE")
async def test_template_dispatch_enq_phase(lsq_enq_ctrl__env):
    """S-ENQ-PHASE (R-DISPATCH-ENQ): current redirect vs previous recoverStall.

    Legal stimulus:
        At cycle N assert a redirectPtr so recoverStall_REG becomes 1.  At N+1
        issue a fully valid dispatch request with redirect=0.  In a separate
        sequence, issue a valid request at M with redirect=1 and drop redirect
        at M+1.

    Independent expected:
        The N+1 request is blocked by the previous-cycle recoverStall_REG, so
        enqLsq.req.valid=0; a fresh N+2 request can be accepted.  The M request
        is blocked by the current redirect; after redirect drops, the next
        eligible request is accepted.  Oracle: ORC-ENQ with the two distinct
        phase terms (model.do_enq(lane, redirect, recover_stall_reg)).

    Completion:
        Compare enqLsq.valid at N+1/N+2 and M/M+1/M+2, and drain/finish so the
        accepted ledger is conserved.
    """
    env = lsq_enq_ctrl__env
    await env.reset()
    ref = _Ref()
    mismatches = []

    lane_a = _dispatch_lane(
        valid=1, rob_idx_flag=1, rob_idx_value=0x21, rob_idx_is_former=1,
        sq_idx_first_flag=0, sq_idx_second_flag=1, sq_idx_value=3,
        lq_idx_flag=0, lq_idx_value=4, iq_accept=1, need_alloc=1)
    lane_b = _dispatch_lane(
        valid=1, rob_idx_flag=0, rob_idx_value=0x32, rob_idx_is_former=0,
        sq_idx_first_flag=1, sq_idx_second_flag=0, sq_idx_value=5,
        lq_idx_flag=1, lq_idx_value=6, iq_accept=1, need_alloc=2)
    lane_c = _dispatch_lane(
        valid=1, rob_idx_flag=1, rob_idx_value=0x43, rob_idx_is_former=0,
        sq_idx_first_flag=0, sq_idx_second_flag=0, sq_idx_value=7,
        lq_idx_flag=0, lq_idx_value=8, iq_accept=1, need_alloc=1)
    lane_d = _dispatch_lane(
        valid=1, rob_idx_flag=0, rob_idx_value=0x54, rob_idx_is_former=1,
        sq_idx_first_flag=1, sq_idx_second_flag=1, sq_idx_value=9,
        lq_idx_flag=1, lq_idx_value=10, iq_accept=1, need_alloc=3)

    await _drive(env, ref, tx.CycleDrive(), ("enq", "recover_stall"),
                 mismatches, "enqphase baseline")
    await _drive(
        env, ref,
        tx.CycleDrive(lq_redirect_ptr=tx.RedirectPtrLq(
            valid=1, flag=0, value=4)),
        ("enq", "recover_stall"), mismatches, "enqphase ptr N")

    n1 = await _drive(env, ref, tx.CycleDrive(dispatch=_dispatch_lanes(lane_a)),
                      ("enq", "recover_stall"), mismatches, "enqphase N+1")
    assert n1.enq[0].valid == 0
    assert n1.dispatch_recover_stall == 1
    pre_recover_n2 = ref.recover_stall
    assert model.do_enq(lane_b, 0, pre_recover_n2) is True
    n2 = await _drive(env, ref, tx.CycleDrive(dispatch=_dispatch_lanes(lane_b)),
                      ("enq", "recover_stall"), mismatches, "enqphase N+2")
    assert n2.enq[0].valid == 0
    n3 = await _drive(env, ref, tx.CycleDrive(), ("enq", "enq_payload"),
                      mismatches, "enqphase N+3")
    assert n3.enq[0].valid == 1
    assert n3.enq_payload(0) == lane_b.payload()

    pre_recover_m = ref.recover_stall
    assert model.do_enq(lane_c, 1, pre_recover_m) is False
    m = await _drive(
        env, ref,
        tx.CycleDrive(redirect=1, dispatch=_dispatch_lanes(lane_c)),
        ("enq",), mismatches, "enqphase M")
    assert m.enq[0].valid == 0
    pre_recover_m1 = ref.recover_stall
    assert model.do_enq(lane_d, 0, pre_recover_m1) is True
    m1 = await _drive(env, ref, tx.CycleDrive(dispatch=_dispatch_lanes(lane_d)),
                      ("enq",), mismatches, "enqphase M+1")
    assert m1.enq[0].valid == 0
    m2 = await _drive(env, ref, tx.CycleDrive(), ("enq", "enq_payload"),
                      mismatches, "enqphase M+2")
    assert m2.enq[0].valid == 1
    assert m2.enq_payload(0) == lane_d.payload()
    await _drive(env, ref, tx.CycleDrive(), ("enq",), mismatches,
                 "enqphase M+3")
    await _drive(env, ref, tx.CycleDrive(), ("enq",), mismatches,
                 "enqphase M+4")

    _assert_clean(mismatches, "S-ENQ-PHASE")
    report = env.finish()
    assert report["offered"] == 4
    assert report["accepted"] == report["forwarded"] == 2
    assert report["drained"] is True


@pytest.mark.scenario("S-FWD-HOLD")
async def test_template_forwarded_hold(lsq_enq_ctrl__env):
    """S-FWD-HOLD (R-ENQLSQ-FWD): old payload retention is not an acceptance.

    Legal stimulus:
        Accept one lane once and observe enqLsq.valid=1.  On the next cycle make
        do_enq false (iqAccept=0) while the payload fields remain.  On the
        following cycle accept a different payload.  Hold at least two cycles.

    Independent expected:
        The non-accept cycle has enqLsq.req.valid=0; the old payload may remain
        but is invalid.  The re-accept cycle has valid=1 and the fields switch
        to the new request.  valid follows the do_enq history only.
        Oracle: ORC-ENQ + ORC-PAYLOAD.

    Completion:
        Compare the accept -> block -> accept valid sequence and the field
        switch, confirm no extra valid cycle, then drain/finish.
    """
    env = lsq_enq_ctrl__env
    await env.reset()
    ref = _Ref()
    mismatches = []

    lane_a = _dispatch_lane(
        valid=1, rob_idx_flag=1, rob_idx_value=0x11, rob_idx_is_former=1,
        sq_idx_first_flag=0, sq_idx_second_flag=1, sq_idx_value=7,
        lq_idx_flag=0, lq_idx_value=2, iq_accept=1, need_alloc=1)
    lane_hold = _dispatch_lane(
        valid=1, rob_idx_flag=1, rob_idx_value=0x11, rob_idx_is_former=1,
        sq_idx_first_flag=0, sq_idx_second_flag=1, sq_idx_value=7,
        lq_idx_flag=0, lq_idx_value=2, iq_accept=0, need_alloc=1)
    lane_b = _dispatch_lane(
        valid=1, rob_idx_flag=0, rob_idx_value=0x77, rob_idx_is_former=0,
        sq_idx_first_flag=1, sq_idx_second_flag=0, sq_idx_value=3,
        lq_idx_flag=1, lq_idx_value=9, iq_accept=1, need_alloc=3)

    await _drive(env, ref, tx.CycleDrive(), ("enq", "enq_payload"),
                 mismatches, "fwdhold baseline")
    offered = await _drive(env, ref,
                           tx.CycleDrive(dispatch=_dispatch_lanes(lane_a)),
                           ("enq", "enq_payload"), mismatches,
                           "fwdhold offer")
    assert offered.enq[0].valid == 0
    accepted = await _drive(env, ref,
                            tx.CycleDrive(dispatch=_dispatch_lanes(lane_hold)),
                            ("enq", "enq_payload"), mismatches,
                            "fwdhold accepted")
    assert accepted.enq[0].valid == 1
    assert accepted.enq_payload(0) == lane_a.payload()
    blocked = await _drive(env, ref,
                           tx.CycleDrive(dispatch=_dispatch_lanes(lane_b)),
                           ("enq", "enq_payload"), mismatches,
                           "fwdhold blocked")
    assert blocked.enq[0].valid == 0
    assert blocked.enq_payload(0) == lane_a.payload()
    switched = await _drive(env, ref, tx.CycleDrive(),
                            ("enq", "enq_payload"), mismatches,
                            "fwdhold switched")
    assert switched.enq[0].valid == 1
    assert switched.enq_payload(0) == lane_b.payload()
    cleared = await _drive(env, ref, tx.CycleDrive(),
                           ("enq", "enq_payload"), mismatches,
                           "fwdhold cleared")
    assert cleared.enq[0].valid == 0

    _assert_clean(mismatches, "S-FWD-HOLD")
    report = env.finish()
    assert report["offered"] == 3
    assert report["accepted"] == report["forwarded"] == 2
    assert report["drained"] is True


@pytest.mark.scenario("S-TAIL-PRIORITY")
async def test_template_tail_priority(lsq_enq_ctrl__env):
    """S-TAIL-PRIORITY (R-TAIL-ADV): redirectPtr > allocation > redirect freeze.

    Legal stimulus:
        Starting from a known tail, exercise lq-only, sq-only and both
        redirectPtr pulses; separately exercise redirect-only; then present
        redirectPtr + a valid allocation + redirect in the same cycle.

    Independent expected:
        On the next edge the overridden LQ/SQ tail equals the redirectPtr
        fields; redirect-only keeps the old tail; the same-cycle priority is
        redirectPtr override > allocation > redirect freeze.  LQ and SQ are
        overridden independently.  Oracle: ORC-TAIL (model.tail_after).

    Completion:
        Compare all four event classes plus the same-cycle priority, and confirm
        toDispatch.headPtr is not changed by the tail override path.  Drain and
        finish.
    """
    env = lsq_enq_ctrl__env
    await env.reset()
    ref = _Ref()
    mismatches = []

    await _drive(env, ref, tx.CycleDrive(),
                 ("rename", "can_accept", "to_dispatch"), mismatches,
                 "tail baseline")

    classes = (
        ("lq only",
         {"lq_redirect_ptr": tx.RedirectPtrLq(valid=1, flag=0, value=7)},
         2, 1),
        ("sq only",
         {"sq_redirect_ptr": tx.RedirectPtrSq(
             valid=1, first_flag=0, second_flag=1, value=9)},
         2, 1),
        ("both",
         {"lq_redirect_ptr": tx.RedirectPtrLq(valid=1, flag=0, value=20),
          "sq_redirect_ptr": tx.RedirectPtrSq(
              valid=1, first_flag=0, second_flag=0, value=30)},
         2, 1),
        ("redirect only", {"redirect": 1}, 2, 1),
        ("same cycle",
         {"redirect": 1,
          "lq_redirect_ptr": tx.RedirectPtrLq(valid=1, flag=0, value=40),
          "sq_redirect_ptr": tx.RedirectPtrSq(
              valid=1, first_flag=0, second_flag=0, value=50)},
         2, 1),
    )
    for label, control, loads, stores in classes:
        tail_override_only = label in ("lq only", "sq only", "both")
        pre_checks = (("rename", "can_accept", "to_dispatch")
                      if tail_override_only
                      else ("rename", "to_dispatch"))
        await _drive(env, ref, tx.CycleDrive(), pre_checks, mismatches,
                     "tail " + label + " pre")

        pre_lq, pre_sq = ref.tail_lq, ref.tail_sq
        drive = tx.CycleDrive(rename=_alloc_rename(loads, stores), **control)
        checks = (("rename", "can_accept", "to_dispatch")
                  if tail_override_only
                  else ("rename", "to_dispatch"))
        controlled = await _drive(env, ref, drive, checks, mismatches,
                                  "tail " + label + " controlled")
        expected_lq, expected_sq = model.tail_after(pre_lq, pre_sq, drive)
        settled = await _drive(env, ref, tx.CycleDrive(), checks, mismatches,
                               "tail " + label + " settled")
        assert settled.rename[0].start.lq == expected_lq
        assert settled.rename[0].start.sq == expected_sq
        assert settled.to_dispatch.lq == tx.LqPtr(0, 0)
        assert settled.to_dispatch.sq == tx.SqPtr(0, 0, 0)

        if label == "lq only":
            assert controlled.can_accept == 1
            assert expected_lq == tx.LqPtr(0, 7)
            assert expected_sq == model.advance_sq(pre_sq, stores)
        elif label == "sq only":
            assert controlled.can_accept == 1
            assert expected_sq == tx.SqPtr(0, 1, 9)
            assert expected_lq == model.advance_lq(pre_lq, loads)
        elif label == "both":
            assert controlled.can_accept == 1
            assert expected_lq == tx.LqPtr(0, 20)
            assert expected_sq == tx.SqPtr(0, 0, 30)
        elif label == "redirect only":
            assert expected_lq == pre_lq and expected_sq == pre_sq
        else:
            assert expected_lq == tx.LqPtr(0, 40)
            assert expected_sq == tx.SqPtr(0, 0, 50)

    _assert_clean(mismatches, "S-TAIL-PRIORITY")
    await env.idle(1)
    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0
    assert report["drained"] is True



@pytest.mark.scenario("S-HEAD-WRAP")
async def test_template_head_wrap(lsq_enq_ctrl__env):
    """S-HEAD-WRAP (R-HEAD-ADV): LQ 119->0 and SQ 63->0 head wrap.

    Legal stimulus:
        Establish head LQ value 118/119 and SQ value 62/63 through legal deq
        history.  Apply exact-boundary counts, maximum deq (LQ 15, SQ 3),
        cross-boundary counts, and a continuous wrap.

    Independent expected:
        LQ crosses 120 by folding value to 0 and flipping flag; SQ follows the
        8-bit {first,second,value} addition.  After the two-edge deq phase,
        toDispatch.headPtr equals ORC-HEAD.  redirect/redirectPtr never change
        the head.  Oracle: ORC-HEAD (model.advance_lq / advance_sq /
        head_after).

    Completion:
        Compare LQ 119->0, SQ 63->0, maximum deq and one continuous wrap, and
        confirm the head is not frozen by redirect.  Drain/finish.
    """
    env = lsq_enq_ctrl__env
    await env.reset()
    ref = _Ref()
    mismatches = []

    await _drive(env, ref, tx.CycleDrive(), ("to_dispatch",), mismatches,
                 "headwrap baseline")
    await _advance_head(env, ref, 119, 63, mismatches, "headwrap preload")
    assert ref.head_lq == tx.LqPtr(0, 119)
    assert ref.head_sq == tx.SqPtr(0, 0, 63)

    await _advance_head(env, ref, 1, 1, mismatches, "headwrap wrap")
    assert ref.head_lq == tx.LqPtr(1, 0)
    assert ref.head_sq == tx.SqPtr(0, 1, 0)

    await _advance_head(env, ref, 15, 3, mismatches, "headwrap max")
    assert ref.head_lq == tx.LqPtr(1, 15)
    assert ref.head_sq == tx.SqPtr(0, 1, 3)

    await _advance_head(env, ref, 105, 0, mismatches, "headwrap cross")
    assert ref.head_lq == tx.LqPtr(0, 0)

    await _advance_head(env, ref, 1, 0, mismatches, "headwrap continuous")
    assert ref.head_lq == tx.LqPtr(0, 1)

    before_redirect = ref.head()
    redirected = await _drive(
        env, ref,
        tx.CycleDrive(
            redirect=1,
            rename=_alloc_rename(2, 2),
            lq_redirect_ptr=tx.RedirectPtrLq(valid=1, flag=0, value=60),
            sq_redirect_ptr=tx.RedirectPtrSq(
                valid=1, first_flag=0, second_flag=1, value=10)),
        ("to_dispatch",), mismatches, "headwrap redirect")
    assert redirected.to_dispatch == before_redirect
    await _drive(env, ref, tx.CycleDrive(), ("to_dispatch",), mismatches,
                 "headwrap redirect settle")
    assert ref.head() == before_redirect

    _assert_clean(mismatches, "S-HEAD-WRAP")
    await env.idle(1)
    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0
    assert report["drained"] is True


@pytest.mark.scenario("S-HEAD-INDEP")
async def test_template_head_independence(lsq_enq_ctrl__env):
    """S-HEAD-INDEP (R-HEAD-ADV): head and tail advance independently.

    Legal stimulus:
        In one cycle drive a Rename allocation, lq/sq deq and
        redirect/redirectPtr together; add control cycles with only deq and
        only allocation.  Start from a known head and tail.

    Independent expected:
        The head advances only from deq history; the tail advances only from
        allocation/override/freeze; redirect does not change the head.  The
        same-cycle combination is independent and does not block either path.
        Oracle: ORC-HEAD + ORC-TAIL.

    Completion:
        Compare toDispatch.headPtr in the combined and deq-only cycles and
        lane0 startPtr in the next cycle, confirm both paths progress
        independently, then drain/finish.
    """
    env = lsq_enq_ctrl__env
    await env.reset()
    ref = _Ref()
    mismatches = []

    await _drive(env, ref, tx.CycleDrive(),
                 ("rename", "can_accept", "to_dispatch"), mismatches,
                 "headindep baseline")

    combined = tx.CycleDrive(
        redirect=1,
        rename=_alloc_rename(2, 2),
        lq_deq_valid=1, lq_deq_bits=2,
        sq_deq_valid=1, sq_deq_bits=1,
        lq_redirect_ptr=tx.RedirectPtrLq(valid=1, flag=0, value=17),
        sq_redirect_ptr=tx.RedirectPtrSq(
            valid=1, first_flag=0, second_flag=0, value=9))
    combined_snapshot = await _drive(
        env, ref, combined, ("rename", "can_accept", "to_dispatch"),
        mismatches, "headindep combined")
    assert combined_snapshot.to_dispatch == tx.LanePtrs(
        lq=tx.LqPtr(0, 0), sq=tx.SqPtr(0, 0, 0))
    # The redirectPtr override is registered: the same-cycle preview still
    # shows the pre-override tail and only the next edge moves it to 17/9.
    assert combined_snapshot.rename[0].start.lq == tx.LqPtr(0, 0)
    assert combined_snapshot.rename[0].start.sq == tx.SqPtr(0, 0, 0)

    await _drive(env, ref, tx.CycleDrive(
        lq_deq_valid=1, lq_deq_bits=3,
        sq_deq_valid=1, sq_deq_bits=2),
        ("rename", "to_dispatch"), mismatches, "headindep deq only")
    await _drive(env, ref, tx.CycleDrive(rename=_alloc_rename(1, 1)),
                 ("rename", "to_dispatch"), mismatches, "headindep alloc only")
    await _drive(env, ref, tx.CycleDrive(), ("rename", "to_dispatch"),
                 mismatches, "headindep flush 1")
    settled = await _drive(env, ref, tx.CycleDrive(),
                           ("rename", "to_dispatch"), mismatches,
                           "headindep flush 2")

    assert settled.to_dispatch.lq == tx.LqPtr(0, 5)
    assert settled.to_dispatch.sq == tx.SqPtr(0, 0, 3)
    assert settled.rename[0].start.lq == tx.LqPtr(0, 18)
    assert settled.rename[0].start.sq == tx.SqPtr(0, 0, 10)
    assert ref.tail_lq == tx.LqPtr(0, 18)
    assert ref.tail_sq == tx.SqPtr(0, 0, 10)

    _assert_clean(mismatches, "S-HEAD-INDEP")
    await env.idle(1)
    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0
    assert report["drained"] is True


@pytest.mark.scenario("S-REC-WINDOW")
async def test_template_recovery_window(lsq_enq_ctrl__env):
    """S-REC-WINDOW (R-REDIRECT-RECOVER): state window vs registered recoverStall.

    Legal stimulus:
        Start from a non-empty queue.  At cycle N raise redirect=1, then release
        in the order lq-only, both high, sq-only, both low, one cycle each.
        Observe canAccept and dispatch.recoverStall on every cycle.

    Independent expected:
        state is established after redirect and canAccept=~state; state is held
        while either recoverStall is high and clears after both are low plus one
        edge.  dispatch.recoverStall is reg(state | redirectUpdate), one cycle
        later than state.  Oracle: ORC-STATE + ORC-REC.

    Completion:
        Compare canAccept and recoverStall per cycle for establish, hold and
        release; do not equate the two outputs on the same cycle.  Drain/finish.
    """
    env = lsq_enq_ctrl__env
    await env.reset()
    ref = _Ref()
    mismatches = []

    await _drive(env, ref, tx.CycleDrive(rename=_alloc_rename(4, 0)),
                 ("rename",), mismatches, "recwindow prefill")
    await _drive(env, ref, tx.CycleDrive(), ("rename",), mismatches,
                 "recwindow prefill settle")

    window = (
        ("c0", tx.CycleDrive()),
        ("c1", tx.CycleDrive(redirect=1)),
        ("c2", tx.CycleDrive(lq_recover_stall=1)),
        ("c3", tx.CycleDrive(lq_recover_stall=1, sq_recover_stall=1)),
        ("c4", tx.CycleDrive(sq_recover_stall=1)),
        ("c5", tx.CycleDrive()),
        ("c6", tx.CycleDrive()),
        ("c7", tx.CycleDrive()),
    )
    observed_can_accept = []
    observed_recover = []
    for label, drive in window:
        snapshot = await _drive(env, ref, drive,
                                ("can_accept", "recover_stall"), mismatches,
                                "recwindow " + label)
        observed_can_accept.append(snapshot.can_accept)
        observed_recover.append(snapshot.dispatch_recover_stall)

    assert observed_can_accept == [1, 1, 0, 0, 0, 0, 1, 1], observed_can_accept
    assert observed_recover == [0, 0, 0, 1, 1, 1, 1, 0], observed_recover
    _assert_clean(mismatches, "S-REC-WINDOW")


@pytest.mark.scenario("S-REC-RELEASE")
async def test_template_recovery_release(lsq_enq_ctrl__env):
    """S-REC-RELEASE (R-REDIRECT-RECOVER): both recoverStall inputs must be low.

    Legal stimulus:
        Establish state=1.  In one run release lq.recoverStall first while
        sq.recoverStall stays high, then release sq.  In a second run release sq
        first and then lq.  All other inputs stay stable.

    Independent expected:
        state clears only on the edge after both recoverStall are low; while
        either is high, canAccept stays 0.  dispatch.recoverStall goes low one
        further cycle after state clears.  Oracle: ORC-STATE + ORC-REC.

    Completion:
        Compare both release orders per cycle and confirm that a single low
        input does not release the window.  Drain/finish.
    """
    env = lsq_enq_ctrl__env
    await env.reset()
    mismatches = []

    async def run_release(label, first_high, second_high):
        await env.reset()
        ref = _Ref()
        await _drive(env, ref, tx.CycleDrive(),
                     ("can_accept", "recover_stall"), mismatches,
                     label + " base")
        cycles = (
            ("c0", tx.CycleDrive(
                redirect=1,
                lq_recover_stall=first_high,
                sq_recover_stall=second_high)),
            ("c1", tx.CycleDrive(lq_recover_stall=first_high)),
            ("c2", tx.CycleDrive(sq_recover_stall=second_high)),
            ("c3", tx.CycleDrive(lq_recover_stall=first_high)),
            ("c4", tx.CycleDrive()),
            ("c5", tx.CycleDrive()),
            ("c6", tx.CycleDrive()),
        )
        can_accept = []
        recover = []
        for cycle_label, drive in cycles:
            snapshot = await _drive(
                env, ref, drive, ("can_accept", "recover_stall"),
                mismatches, label + " " + cycle_label)
            can_accept.append(snapshot.can_accept)
            recover.append(snapshot.dispatch_recover_stall)
        return can_accept, recover

    lq_can, lq_rec = await run_release("lq first", 1, 0)
    sq_can, sq_rec = await run_release("sq first", 0, 1)

    expected_can = [1, 0, 0, 0, 0, 1, 1]
    expected_rec = [0, 0, 1, 1, 1, 1, 0]
    assert lq_can == expected_can, lq_can
    assert lq_rec == expected_rec, lq_rec
    assert sq_can == expected_can, sq_can
    assert sq_rec == expected_rec, sq_rec
    _assert_clean(mismatches, "S-REC-RELEASE")


def _check_reset_pointers(snapshot, label, mismatches):
    """Compare the reset registers that stay observable under quiet inputs."""
    _note(mismatches, label, "toDispatch.lq",
          tx.LqPtr(0, 0), snapshot.to_dispatch.lq)
    _note(mismatches, label, "toDispatch.sq",
          tx.SqPtr(0, 0, 0), snapshot.to_dispatch.sq)
    _note(mismatches, label, "rename.canAccept", 1, snapshot.can_accept)
    _note(mismatches, label, "tail.lq",
          tx.LqPtr(0, 0), snapshot.rename[0].start.lq)
    _note(mismatches, label, "tail.sq",
          tx.SqPtr(0, 0, 0), snapshot.rename[0].start.sq)


@pytest.mark.scenario("S-RESET-CLEAR")
async def test_template_reset_clear(lsq_enq_ctrl__env):
    """S-RESET-CLEAR (R-RESET): asynchronous reset high clears the state immediately.

    Legal stimulus:
        Use legal history to establish nonzero LQ/SQ pointers (including LQ
        flag=1 and an SQ two-flag value), nonzero lqDeq/sqDeq and state=1.
        Assert reset=1 between clock edges (environment reset control, no clock
        step) and hold it for two cycles.

    Independent expected:
        The listed registers clear asynchronously and immediately: lqDeq,
        sqDeq, LQ/SQ head and tail pointers, and state all become 0; during
        reset toDispatch.headPtr=0 and rename.canAccept=1 without waiting for a
        clock edge.  Oracle: ORC-RESET.  Unreset registered outputs are out of
        this scenario (OPEN-RESET-01/02 remain open).

    Completion:
        Compare all cleared fields immediately after reset is raised, hold two
        cycles and confirm no change, and exclude first-edge registered outputs
        from this expectation.  Finish the environment cleanly.
    """
    env = lsq_enq_ctrl__env
    await env.reset()
    ref = _Ref()
    mismatches = []

    await _drive(env, ref, tx.CycleDrive(
        lq_deq_valid=1, lq_deq_bits=3,
        sq_deq_valid=1, sq_deq_bits=2), ("rename",), mismatches,
        "resetclear head 0")
    await _drive(env, ref, tx.CycleDrive(), ("rename",), mismatches,
                 "resetclear head 1")
    await _drive(env, ref, tx.CycleDrive(), ("rename",), mismatches,
                 "resetclear head 2")
    assert ref.head_lq == tx.LqPtr(0, 3)
    assert ref.head_sq == tx.SqPtr(0, 0, 2)

    await _drive(env, ref, tx.CycleDrive(
        redirect=1,
        rename=_alloc_rename(1, 1),
        lq_recover_stall=1,
        lq_redirect_ptr=tx.RedirectPtrLq(valid=1, flag=1, value=5),
        sq_redirect_ptr=tx.RedirectPtrSq(
            valid=1, first_flag=1, second_flag=1, value=3),
    ), ("rename",), mismatches, "resetclear pointers")
    await _drive(env, ref, tx.CycleDrive(lq_recover_stall=1),
                 ("rename",), mismatches, "resetclear hold 1")
    await _drive(env, ref, tx.CycleDrive(lq_recover_stall=1),
                 ("rename",), mismatches, "resetclear hold 2")
    await _drive(env, ref, tx.CycleDrive(
        lq_deq_valid=1, lq_deq_bits=1,
        sq_deq_valid=1, sq_deq_bits=1,
        lq_recover_stall=1), ("rename",), mismatches, "resetclear deq")
    assert ref.tail_lq == tx.LqPtr(1, 5)
    assert ref.tail_sq == tx.SqPtr(1, 1, 3)
    assert ref.lq_deq == 1 and ref.sq_deq == 1

    immediate = await env.assert_reset()
    _check_reset_outputs(immediate, "resetclear immediate", mismatches)
    held = await env.hold_reset(2)
    for index, snapshot in enumerate(held):
        _check_reset_outputs(snapshot, "resetclear held %d" % index, mismatches)
    await env.release_reset()
    for index in range(2):
        snapshot = await env.step(tx.CycleDrive(), check=False)
        _check_reset_outputs(snapshot, "resetclear released %d" % index,
                             mismatches)

    _assert_clean(mismatches, "S-RESET-CLEAR")
    await env.reset()
    await env.idle(1)
    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0
    assert report["drained"] is True


@pytest.mark.scenario("S-RESET-NONZERO")
async def test_template_reset_nonzero(lsq_enq_ctrl__env):
    """S-RESET-NONZERO (R-RESET): nonzero prestate classes all reset identically.

    Legal stimulus:
        Build three prestate classes: LQ-only nonzero, SQ-only nonzero, and both
        LQ/SQ flags nonzero with state=1 and nonzero deq counts.  Raise reset=1
        and hold at least one cycle for each class.

    Independent expected:
        All classes end at the same asynchronous clear: head/tail flag and
        value 0, lqDeq/sqDeq 0, state 0, toDispatch.headPtr 0 and
        rename.canAccept 1.  The prestate difference must not survive reset.
        Oracle: ORC-RESET.

    Completion:
        Compare every cleared field for each class and confirm no residual flag
        or count, then finish the environment cleanly.
    """
    env = lsq_enq_ctrl__env
    await env.reset()
    mismatches = []

    async def build_lq():
        await env.step(tx.CycleDrive(lq_deq_valid=1, lq_deq_bits=6))
        await env.step(tx.CycleDrive())
        await env.step(tx.CycleDrive())
        await env.step(tx.CycleDrive(
            rename=_alloc_rename(1, 0),
            lq_deq_valid=1, lq_deq_bits=1,
            lq_redirect_ptr=tx.RedirectPtrLq(valid=1, flag=1, value=7)))

    async def build_sq():
        await env.step(tx.CycleDrive(sq_deq_valid=1, sq_deq_bits=3))
        await env.step(tx.CycleDrive())
        await env.step(tx.CycleDrive())
        await env.step(tx.CycleDrive(
            rename=_alloc_rename(0, 1),
            sq_deq_valid=1, sq_deq_bits=1,
            sq_redirect_ptr=tx.RedirectPtrSq(
                valid=1, first_flag=1, second_flag=0, value=5)))

    async def build_both():
        await env.step(tx.CycleDrive(
            lq_deq_valid=1, lq_deq_bits=4,
            sq_deq_valid=1, sq_deq_bits=1))
        await env.step(tx.CycleDrive())
        await env.step(tx.CycleDrive())
        await env.step(tx.CycleDrive(
            redirect=1,
            rename=_alloc_rename(1, 1),
            lq_recover_stall=1,
            lq_deq_valid=1, lq_deq_bits=1,
            sq_deq_valid=1, sq_deq_bits=1,
            lq_redirect_ptr=tx.RedirectPtrLq(valid=1, flag=1, value=9),
            sq_redirect_ptr=tx.RedirectPtrSq(
                valid=1, first_flag=1, second_flag=1, value=6)))
        await env.step(tx.CycleDrive(
            lq_recover_stall=1,
            lq_deq_valid=1, lq_deq_bits=1,
            sq_deq_valid=1, sq_deq_bits=1))
        await env.step(tx.CycleDrive(
            lq_recover_stall=1,
            lq_deq_valid=1, lq_deq_bits=1,
            sq_deq_valid=1, sq_deq_bits=1))

    classes = (("lq only", build_lq), ("sq only", build_sq),
               ("both flags", build_both))
    for label, builder in classes:
        await env.reset()
        await builder()
        immediate = await env.assert_reset()
        _check_reset_outputs(immediate, "resetnonzero " + label + " immediate",
                             mismatches)
        held = await env.hold_reset(1)
        for index, snapshot in enumerate(held):
            _check_reset_outputs(
                snapshot, "resetnonzero " + label + " held %d" % index,
                mismatches)
        await env.release_reset()

    _assert_clean(mismatches, "S-RESET-NONZERO")
    await env.reset()
    await env.idle(1)
    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0
    assert report["drained"] is True


@pytest.mark.scenario("S-RESET-QUIET")
async def test_template_reset_quiet(lsq_enq_ctrl__env):
    """S-RESET-QUIET (R-RESET): inputs during reset do not rewrite reset state.

    Legal stimulus:
        While reset=1, keep driving known Rename requests, dispatch requests,
        deq, redirect, redirectPtr and recoverStall combinations for at least
        two cycles.

    Independent expected:
        Reset registers stay 0: the head/tail pointers do not respond to
        allocation or deq, state stays 0 and canAccept stays 1.  The
        first-cycle enqLsq/dispatch registered-output values are not treated as
        reset values (OPEN-RESET-01/02 stay open).  Oracle: ORC-RESET +
        ORC-STATE.

    Completion:
        Compare pointers/state/canAccept on every reset-high cycle, confirm the
        inputs did not rewrite the reset state, leave registered-output first
        cycles as a separate gap, and finish cleanly.
    """
    env = lsq_enq_ctrl__env
    await env.reset()
    mismatches = []

    await env.step(tx.CycleDrive(
        redirect=1,
        rename=_alloc_rename(1, 1),
        lq_recover_stall=1,
        lq_deq_valid=1, lq_deq_bits=5,
        sq_deq_valid=1, sq_deq_bits=2,
        lq_redirect_ptr=tx.RedirectPtrLq(valid=1, flag=1, value=9),
        sq_redirect_ptr=tx.RedirectPtrSq(
            valid=1, first_flag=1, second_flag=1, value=6)))
    await env.step(tx.CycleDrive(lq_recover_stall=1))
    await env.step(tx.CycleDrive(lq_recover_stall=1))

    immediate = await env.assert_reset()
    _check_reset_pointers(immediate, "resetquiet immediate", mismatches)

    quiet_one = tx.CycleDrive(
        redirect=1,
        rename=_alloc_rename(2, 1),
        dispatch=_dispatch_lanes(
            _dispatch_lane(valid=1, rob_idx_value=0x21, iq_accept=1,
                           need_alloc=1),
            _dispatch_lane(valid=1, rob_idx_value=0x32, iq_accept=0,
                           need_alloc=2)),
        lq_deq_valid=1, lq_deq_bits=3,
        sq_deq_valid=1, sq_deq_bits=2,
        lq_redirect_ptr=tx.RedirectPtrLq(valid=1, flag=0, value=9),
        sq_redirect_ptr=tx.RedirectPtrSq(
            valid=1, first_flag=0, second_flag=1, value=4),
        lq_recover_stall=1, sq_recover_stall=1)
    quiet_two = tx.CycleDrive(
        redirect=0,
        rename=_alloc_rename(0, 2),
        dispatch=_dispatch_lanes(
            _dispatch_lane(valid=1, rob_idx_value=0x43, iq_accept=1,
                           need_alloc=3)),
        lq_deq_valid=1, lq_deq_bits=7,
        sq_deq_valid=1, sq_deq_bits=3,
        lq_redirect_ptr=tx.RedirectPtrLq(valid=1, flag=1, value=11),
        sq_redirect_ptr=tx.RedirectPtrSq(
            valid=1, first_flag=1, second_flag=1, value=8),
        lq_recover_stall=0, sq_recover_stall=1)

    first = await env.step(quiet_one, check=False)
    _check_reset_pointers(first, "resetquiet cycle 1", mismatches)
    second = await env.step(quiet_two, check=False)
    _check_reset_pointers(second, "resetquiet cycle 2", mismatches)

    await env.release_reset()
    for index in range(2):
        snapshot = await env.step(tx.CycleDrive(), check=False)
        _check_reset_pointers(snapshot, "resetquiet released %d" % index,
                              mismatches)

    _assert_clean(mismatches, "S-RESET-QUIET")
    await env.reset()
    await env.idle(1)
    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0
    assert report["drained"] is True


# ---------------------------------------------------------------------------
# Stage 17: constrained-random extensions
#
# Random only widens the legal input/history space of scenarios whose directed
# sampling is a small representative subset of a large combinatorial domain.
# The independent expected value and the completion obligation are unchanged:
# every random cycle still goes through _Ref (model.preview / model.do_enq /
# model.tail_after) and the same exported-field comparison.
# ---------------------------------------------------------------------------

_RANDOM_FU_CODES = (0, FU_LOAD, FU_STORE, FU_BOTH)


def _random_rename_lanes(rng):
    """One legal 8-lane Rename request with random valid/fuType combinations.

    Invalid lanes may carry nonzero fuType bits: the request remains legal
    because valid=0 withdraws the lane, and the independent preview must give it
    zero offset rather than counting those bits.
    """
    lanes = []
    for _ in range(tx.LANES):
        lanes.append(RenameLane(
            valid=int(rng.random() < 0.7),
            fu_type=rng.choice(_RANDOM_FU_CODES)))
    return tuple(lanes)


def _random_dispatch_lanes(rng):
    """One legal 8-lane Dispatch request with random identity and controls.

    redirect/recoverStall stay low here so this case stays inside
    R-DISPATCH-ENQ / R-ENQLSQ-FWD.  The forwarded payload fields get fresh
    random values on every lane so cross-lane field mixing cannot hide behind
    equal constants.  iq_accept and needAlloc are driven independently.
    """
    lanes = []
    for _ in range(tx.LANES):
        lanes.append(DispatchLane(
            valid=int(rng.random() < 0.7),
            rob_idx_flag=rng.randrange(2),
            rob_idx_value=rng.randrange(1 << 8),
            rob_idx_is_former=rng.randrange(2),
            sq_idx_first_flag=rng.randrange(2),
            sq_idx_second_flag=rng.randrange(2),
            sq_idx_value=rng.randrange(tx.SQ_RING),
            lq_idx_flag=rng.randrange(2),
            lq_idx_value=rng.randrange(tx.LQ_RING),
            iq_accept=int(rng.random() < 0.7),
            need_alloc=rng.randrange(4)))
    return tuple(lanes)


@pytest.mark.random
@pytest.mark.scenario("S-CLS-MIX", "S-CLS-INVALID",
                      "S-RPTR-LQ-PREFIX", "S-RPTR-SQ-PREFIX")
async def test_random_rename_lane_mix(lsq_enq_ctrl__env, lsq_enq_ctrl__seed):
    """Constrained-random 8-lane Rename classification and pointer preview.

    S-CLS-MIX / S-CLS-INVALID / S-RPTR-LQ-PREFIX / S-RPTR-SQ-PREFIX.

    Legal stimulus:
        Ten consecutive cycles of a complete 8-lane Rename request whose
        valid bits and fuType[17:16] codes (00/10/01/11) are drawn from
        random.Random(native_seed).  An invalid lane may carry nonzero fuType
        bits; that is a legal withdrawn lane, not an out-of-domain probe.  No
        redirect/redirectPtr/deq/dispatch is asserted, so LQ stays well inside
        the 120-entry ring (at most 80 loads) and SQ inside its ring.

    Independent expected:
        model.preview(current tail, lane) for every lane start/end pointer and
        model.tail_after for the next-cycle lane0 pointer; rename.canAccept is
        -state and stays 1.  The expected value never reads the DUT registers.

    Completion:
        Compare all 8 lanes on every random cycle, then drain one idle edge and
        finish with no enq obligation (offered=accepted=forwarded=0, drained).
    """
    env = lsq_enq_ctrl__env
    seed = lsq_enq_ctrl__seed
    seed_value = int(seed)
    rng = random.Random(seed_value)
    stimulus = hashlib.sha256()
    await env.reset()
    ref = _Ref()
    mismatches = []

    for cycle in range(10):
        lanes = _random_rename_lanes(rng)
        stimulus.update(repr(lanes).encode("utf-8"))
        await _drive(env, ref, tx.CycleDrive(rename=lanes),
                     ("rename", "can_accept"), mismatches,
                     "random rename %d seed %d" % (cycle, seed_value))

    print("random rename lane mix seed=%d cycles=10 stimulus_sha256=%s" % (
        seed_value, stimulus.hexdigest()))
    _assert_clean(mismatches, "random rename lane mix seed %d" % seed_value)
    await env.idle(1)
    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0
    assert report["drained"] is True


@pytest.mark.random
@pytest.mark.scenario("S-ENQ-LANES", "S-FWD-PAYLOAD")
async def test_random_dispatch_lane_truth(lsq_enq_ctrl__env, lsq_enq_ctrl__seed):
    """Constrained-random per-lane Dispatch acceptance and payload forwarding.

    S-ENQ-LANES / S-FWD-PAYLOAD.

    Legal stimulus:
        Eight consecutive cycles of a complete 8-lane Dispatch request whose
        valid/iqAccept/needAlloc bits and every exported identity field
        (robIdx, SQ pointer, LQ pointer) are drawn from
        random.Random(native_seed).  redirect and both recoverStall inputs stay
        low, so every lane is inside R-DISPATCH-ENQ's legal domain.  The enq
        ledger is drained by one idle edge and env.finish().

    Independent expected:
        model.do_enq(lane, redirect=0, recoverStall_REG=0) per lane decides the
        registered enqLsq.valid; accepted lanes must forward exactly their own
        previous-cycle payload fields and every lane's needAlloc is compared
        bit-exactly, including blocked lanes.  Expected values never read the
        DUT.

    Completion:
        Compare enq valid, needAlloc and per-lane payload on every cycle; total
        accepted equals total forwarded on the drained ledger.
    """
    env = lsq_enq_ctrl__env
    seed = lsq_enq_ctrl__seed
    seed_value = int(seed)
    rng = random.Random(seed_value)
    stimulus = hashlib.sha256()
    await env.reset()
    ref = _Ref()
    mismatches = []
    accepted_total = 0

    for cycle in range(8):
        lanes = _random_dispatch_lanes(rng)
        stimulus.update(repr(lanes).encode("utf-8"))
        await _drive(env, ref, tx.CycleDrive(dispatch=lanes),
                     ("enq", "enq_payload", "need_alloc"), mismatches,
                     "random dispatch %d seed %d" % (cycle, seed_value))
        accepted_total += sum(
            int(model.do_enq(lane, 0, 0)) for lane in lanes)

    print("random dispatch lane truth seed=%d cycles=8 accepted=%d "
          "stimulus_sha256=%s" % (seed_value, accepted_total,
                                  stimulus.hexdigest()))
    _assert_clean(mismatches, "random dispatch lane truth seed %d" % seed_value)
    await env.idle(1)
    report = env.finish()
    assert report["accepted"] == accepted_total
    assert report["forwarded"] == accepted_total
    assert report["drained"] is True



# ---------------------------------------------------------------------------
# Stage 18: native toggle breadth sweep
#
# The directed selection already proves the behaviour of every exported field.
# What stayed at zero was only the bit-level value space of legal carriers
# (fuType high bits, robIdx/lqIdx/sqIdx bits, flag and needAlloc bits).  This
# node keeps the same transactions, the same _Ref oracle and the same exported
# comparison, and only widens those carriers inside their legal domain.
# ---------------------------------------------------------------------------

_BIT_SWEEP_ROWS = (
    # fuType, robIdx, lqIdx, sqIdx, needAlloc, iqAccept
    (0x00000000, 0x00, 0, 0, 0, 0),
    (0xFFFFFFFF, 0xFF, 119, 63, 3, 1),
    (0xAAAAAAAA, 0xAA, 85, 42, 1, 1),
    (0x55555555, 0x55, 42, 21, 2, 1),
    (0x00000000, 0x00, 0, 0, 1, 1),
    (0x00000000, 0x00, 0, 0, 1, 1),
    (0x00000000, 0x00, 0, 0, 1, 0),
)


def _bit_sweep_drive(cycle, fu_type, rob_idx, lq_idx, sq_idx, need_alloc,
                     iq_accept):
    """One legal 8-lane Rename+Dispatch drive with every bit carrier filled."""
    rename = tuple(RenameLane(valid=1, fu_type=fu_type) for _ in range(tx.LANES))
    dispatch = []
    for lane in range(tx.LANES):
        phase = (cycle + lane) & 1
        slow = ((cycle + lane) >> 1) & 1
        dispatch.append(DispatchLane(
            valid=1,
            rob_idx_flag=phase,
            rob_idx_value=rob_idx,
            rob_idx_is_former=slow,
            sq_idx_first_flag=phase,
            sq_idx_second_flag=slow,
            sq_idx_value=sq_idx,
            lq_idx_flag=slow,
            lq_idx_value=lq_idx,
            iq_accept=iq_accept,
            need_alloc=need_alloc))
    return tx.CycleDrive(rename=rename, dispatch=tuple(dispatch))


@pytest.mark.api
async def test_api_input_bit_sweep(lsq_enq_ctrl__env):
    """Drive every bit of the exported legal input carriers in both directions.

    Legal stimulus:
        Seven consecutive cycles of a complete 8-lane Rename+Dispatch request
        (the last three all-zero rows forward a zero payload so both toggle
        directions are observed on the registered copies).
        R-CLASSIFY only consumes fuType[17:16]; every other fuType bit is
        outside this layer's contract (S-OOD-FUTYPE), so 0x00000000 /
        0xFFFFFFFF / 0xAAAAAAAA / 0x55555555 are legal carriers rather than
        invalid probes.  lqIdx stays inside the 120-entry ring (0/119/85/42),
        sqIdx inside the 64-entry ring (0/63/42/21), robIdx is any 8-bit value,
        and every flag / needAlloc bit walks 0,1,0,1,0.  No redirect and no
        dequeue; two final idle cycles toggle sq.recoverStall 0->1->0 while
        state stays 0, so at most 40 loads enter the 120-entry LQ.

    Independent expected:
        _Ref (model.preview / model.do_enq / model.tail_after) derives the
        preview pointers, enq valid, needAlloc and the forwarded payload from
        the specification model; no expectation reads a DUT register.

    Completion:
        Compare rename preview, canAccept, enq valid, needAlloc and the
        forwarded payload on all five cycles, then drain one idle edge and
        require a closed ledger.
    """
    env = lsq_enq_ctrl__env
    await env.reset()
    ref = _Ref()
    mismatches = []
    accepted_total = 0

    for cycle, (fu_type, rob_idx, lq_idx, sq_idx, need_alloc,
                iq_accept) in enumerate(_BIT_SWEEP_ROWS):
        drive = _bit_sweep_drive(cycle, fu_type, rob_idx, lq_idx, sq_idx,
                                 need_alloc, iq_accept)
        await _drive(env, ref, drive,
                     ("rename", "can_accept", "enq", "enq_payload",
                      "need_alloc"),
                     mismatches, "input bit sweep %d" % cycle)
        accepted_total += sum(
            int(model.do_enq(lane, 0, 0)) for lane in drive.dispatch)

    for label, drive in (
        ("recover stall assert", tx.CycleDrive(sq_recover_stall=1)),
        ("recover stall release", tx.CycleDrive()),
    ):
        await _drive(env, ref, drive,
                     ("rename", "can_accept", "recover_stall", "enq"),
                     mismatches, "input bit sweep " + label)

    _assert_clean(mismatches, "input bit sweep")
    await env.idle(1)
    report = env.finish()
    assert report["accepted"] == accepted_total
    assert report["forwarded"] == accepted_total
    assert report["drained"] is True


_POINTER_STREAM_CYCLES = 170


@pytest.mark.api
async def test_api_pointer_stream_sweep(lsq_enq_ctrl__env):
    """Walk LQ/SQ tail and head through whole rings with a legal steady stream.

    Legal stimulus:
        One hundred and seventy cycles of a self-sustaining stream.  A short
        prologue walks the LQ head value to 0x6C with 6 loads + 2 stores and a
        balanced 6-entry dequeue, then stalls the dequeue for one edge so the
        registered lqDeq settles to zero at head value 0x70.  While the head
        holds at 0x70 the queue accumulates at most 18 in-flight loads, then one
        legal 15-entry dequeue is armed, making the 7-bit head+deq sum
        0x70+0x0F = 0x81 on the following edge.  The remaining cycles allocate
        2..5 loads plus 2 stores and dequeue exactly the allocated load count
        and the two stores, so LQ occupancy stays small and never approaches the
        120-entry limit.  Dispatch enqueues all allocated lanes with rotating
        robIdx/lqIdx/sqIdx identities, while tail and head pointers walk the
        whole 120-entry LQ and 64-entry SQ rings, including the 119->0 LQ wrap
        and the 128/256 SQ head-flag crossings.

    Independent expected:
        _Ref (model.preview / model.do_enq / model.tail_after /
        model.head_after) computes the lane pointers, canAccept, head pointer,
        enq valid, needAlloc and forwarded payload from the specification model.

    Completion:
        Compare the preview, canAccept, toDispatch head pointer, enq valid,
        needAlloc and payload on all one hundred and seventy cycles, then drain one idle edge and
        require a closed ledger.
    """
    env = lsq_enq_ctrl__env
    await env.reset()
    ref = _Ref()
    mismatches = []
    accepted_total = 0
    wide_dequeue_state = "walk"

    for cycle in range(_POINTER_STREAM_CYCLES):
        if wide_dequeue_state == "walk":
            if ref.head_lq.value >= 0x6C:
                # one zero-deq edge: lqDeq (registered) becomes zero while the
                # 7-bit head advances 0x6C + 6 = 0x72
                loads, stores = 6, 2
                lq_deq_valid, lq_deq_bits = 0, 0
                wide_dequeue_state = "settle"
            else:
                # walk the head value up with a balanced enqueue/dequeue rate
                loads, stores = 6, 2
                lq_deq_valid, lq_deq_bits = 1, 6
        elif wide_dequeue_state == "settle":
            if (ref.head_lq.value == 0x72
                    and ref.lq_deq == 0
                    and ref.lq_occupancy() >= 15):
                # arm a legal 15-entry dequeue; with the registered lqDeq still
                # zero the head holds, and the next edge evaluates 0x72 + 0x0F
                loads, stores = 0, 0
                lq_deq_valid, lq_deq_bits = 1, 15
                wide_dequeue_state = "fire"
            else:
                # hold the head while the in-flight load count grows
                loads, stores = 6, 2
                lq_deq_valid, lq_deq_bits = 0, 0
        else:
            loads, stores = 2 + (cycle % 4), 2
            lq_deq_valid, lq_deq_bits = 1, loads
        rename = _alloc_rename(loads, stores)
        rob_idx = (cycle * 37) & 0xFF
        lq_idx = (cycle * 11) % tx.LQ_RING
        sq_idx = (cycle * 5) % tx.SQ_RING
        dispatch = []
        for lane in range(tx.LANES):
            active = lane < loads + stores
            dispatch.append(DispatchLane(
                valid=int(active),
                rob_idx_flag=cycle & 1,
                rob_idx_value=rob_idx,
                rob_idx_is_former=(cycle >> 1) & 1,
                sq_idx_first_flag=(cycle >> 2) & 1,
                sq_idx_second_flag=(cycle >> 3) & 1,
                sq_idx_value=sq_idx,
                lq_idx_flag=(cycle >> 4) & 1,
                lq_idx_value=lq_idx,
                iq_accept=int(active),
                need_alloc=(cycle + lane) & 3))
        drive = tx.CycleDrive(
            rename=rename, dispatch=tuple(dispatch),
            lq_deq_valid=lq_deq_valid, lq_deq_bits=lq_deq_bits,
            sq_deq_valid=1, sq_deq_bits=stores)
        await _drive(env, ref, drive,
                     ("rename", "can_accept", "to_dispatch", "enq",
                      "enq_payload", "need_alloc"),
                     mismatches, "pointer stream %d" % cycle)
        accepted_total += sum(
            int(model.do_enq(lane, 0, 0)) for lane in drive.dispatch)

    _assert_clean(mismatches, "pointer stream sweep")
    await env.idle(1)
    report = env.finish()
    assert report["accepted"] == accepted_total
    assert report["forwarded"] == accepted_total
    assert report["drained"] is True
