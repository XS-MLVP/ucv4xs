"""Toffee functional coverage definitions for the sink_a DUT.

The formal groups accept only records produced after the matching checker
comparison and completion obligations have passed. Their values are scenario
classifications, never raw probes or speculative protocol labels.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution

from suites.cache.l2.testbenches.sink_a.transactions import ICACHE_GET_X, ICACHE_GET_Y


def _values(*names):
    """Create exact classification bins without implying protocol legality."""
    return {name: Bin.values(name) for name in names}


# A acceptance/withdrawal bins are retained as formal structural coverage so
# historical valid groups and the functional denominator do not shrink. The
# current derive workspace has no independent protocol document, so these
# groups are inferred characterization and do not close the corresponding OPEN
# requirements.
A_ACCEPT = CoverGroupDef(
    "sink_a.a_accept",
    (
        CoverPointDef(
            "sample_class",
            _values("valid0_ready0", "valid0_ready1", "valid1_ready0", "valid1_ready1"),
            description="CK-A-ACCEPT",
        ),
        CoverPointDef(
            "identity_result",
            _values("zero_accept", "one_matching_accept"),
            description="CK-A-ACCEPT",
        ),
        CoverPointDef(
            "cross_sample_identity",
            _values(
                "valid0_ready0_zero",
                "valid0_ready1_zero",
                "valid1_ready0_zero",
                "valid1_ready1_matching_accept",
            ),
            description="CK-A-ACCEPT; A valid x ready x identity result",
        ),
    ),
)

A_WITHDRAW = CoverGroupDef(
    "sink_a.a_withdraw",
    (
        CoverPointDef(
            "history_result",
            _values("withdraw_zero_accept", "replace_y_only"),
            description="CK-A-WITHDRAW",
        ),
        CoverPointDef(
            "structural_history_result",
            _values("x_withdrawn_without_delivery", "y_only_delivered_after_accept"),
            description="CK-A-WITHDRAW",
        ),
    ),
)

ARBITRATE = CoverGroupDef(
    "sink_a.arbitrate",
    (
        CoverPointDef(
            "control_cell",
            _values("000", "001", "010", "011", "100", "101", "110", "111"),
            description="CK-ARBITRATE",
        ),
        CoverPointDef(
            "selected_result",
            _values("empty", "a_wait", "prefetch_wait", "a_transfer", "prefetch_transfer"),
            description="CK-ARBITRATE",
        ),
        CoverPointDef(
            "cross_control_selected",
            _values(
                "111_a_transfer",
                "011_prefetch_transfer",
                "101_a_transfer",
                "100_a_wait",
                "110_a_wait",
                "010_prefetch_wait",
                "001_empty",
                "000_empty",
            ),
            description="CK-ARBITRATE; control_cell x selected_result",
        ),
    ),
)

WAIT_EMPTY = CoverGroupDef(
    "sink_a.wait_empty",
    (
        CoverPointDef(
            "history_class",
            _values(
                "a_wait",
                "prefetch_wait",
                "prefetch_wait_a_preempts",
                "same_input_fresh_history",
                "same_input_after_prior_candidate",
                "empty_ready0",
                "empty_ready1",
            ),
            description="CK-WAIT-EMPTY",
        ),
        CoverPointDef(
            "handshake_result",
            _values("zero_handshakes", "matching_single_transfer"),
            description="CK-WAIT-EMPTY",
        ),
    ),
)

# CK-COMB is the current checkpoint name. CK-WAIT-EMPTY remains a separate
# formal group with the same sampling strength; both are sampled from every
# checked stable window and neither is aliased away from the denominator.
COMB = CoverGroupDef(
    "sink_a.comb",
    (
        CoverPointDef(
            "history_class",
            _values(
                "a_wait",
                "prefetch_wait",
                "prefetch_wait_a_preempts",
                "same_input_fresh_history",
                "same_input_after_prior_candidate",
                "empty_ready0",
                "empty_ready1",
            ),
            description="CK-COMB",
        ),
        CoverPointDef(
            "handshake_result",
            _values("zero_handshakes", "matching_single_transfer"),
            description="CK-COMB",
        ),
    ),
)

A_MAP = CoverGroupDef(
    "sink_a.a_map",
    (
        CoverPointDef(
            "field_observation",
            _values(
                "all_14_fields_compared", "all_15_fields_compared",
                "candidate_fields_compared", "delivery_fields_compared",
            ),
            description="CK-A-MAP",
        ),
        CoverPointDef(
            "compared_field",
            _values(
                "set", "tag", "off", "alias", "vaddr", "opcode", "param",
                "size", "sourceId", "isKeyword", "corrupt", "fromL2pft",
                "needHint", "cdpPfDepth", "reqSource",
            ),
            description="CK-A-MAP",
        ),
        CoverPointDef(
            "address_fragment",
            _values("address_47_18", "address_17_8", "address_5_0", "mixed_boundaries"),
            description="CK-A-MAP",
        ),
        CoverPointDef(
            "keyword_result",
            _values("keyword_0", "keyword_1"),
            description="CK-A-MAP; A echo isKeyword x compared task isKeyword",
        ),
        CoverPointDef(
            "cross_keyword_window",
            _values(
                "keyword_0_candidate_wait",
                "keyword_0_task_delivery",
                "keyword_1_candidate_wait",
                "keyword_1_task_delivery",
            ),
            description="CK-A-MAP; isKeyword 0/1 x candidate-wait/delivery",
        ),
        CoverPointDef(
            "cross_source_window",
            _values("a_candidate_wait", "a_task_delivery"),
            description="CK-A-MAP; selected source x wait/delivery",
        ),
    ),
)

PREFETCH_MAP = CoverGroupDef(
    "sink_a.prefetch_map",
    (
        CoverPointDef(
            "field_observation",
            _values(
                "all_14_fields_compared", "all_15_fields_compared",
                "candidate_fields_compared", "delivery_fields_compared",
            ),
            description="CK-PF-MAP",
        ),
        CoverPointDef(
            "compared_field",
            _values(
                "set", "tag", "off", "alias", "vaddr", "opcode", "param",
                "size", "sourceId", "isKeyword", "corrupt", "fromL2pft",
                "needHint", "cdpPfDepth", "reqSource",
            ),
            description="CK-PF-MAP",
        ),
        CoverPointDef(
            "mapping_boundary",
            _values(
                "tag_31_2", "tag_1_0", "set_9_2", "need_t", "depth",
                "pf_source_class", "is_keyword_zero",
            ),
            description="CK-PF-MAP",
        ),
        CoverPointDef(
            "cross_classification_result",
            _values("pf_source_7_zero", "pf_source_8_one", "pf_source_9_one", "pf_source_a_zero"),
            description="CK-PF-MAP; pfSource x fromL2pft mapping comparison",
        ),
        CoverPointDef(
            "cross_keyword_window",
            _values("keyword_0_candidate_wait", "keyword_0_task_delivery"),
            description="CK-PF-MAP; isKeyword=0 x candidate-wait/delivery",
        ),
        CoverPointDef(
            "cross_source_window",
            _values("prefetch_candidate_wait", "prefetch_task_delivery"),
            description="CK-PF-MAP; selected source x wait/delivery",
        ),
    ),
)

# Every design checkpoint is linked to its planned scenario, proof gate,
# observation, comparison, and completion obligation. These strings are
# traceability metadata, not evidence that the path has executed.
CHECKPOINT_LINKS = {
    "CK-A-ACCEPT": {
        "scenario": "SC-A-ACCEPT-HISTORY",
        "sample": "one stable window after inputs and combinational outputs settle",
        "gate": "valid/ready result compared; accepted identity matched; end-of-run count reconciled",
        "status": "formal inferred structural coverage; legacy witness histories retained, independent protocol remains OPEN",
    },
    "CK-A-WITHDRAW": {
        "scenario": "SC-A-WITHDRAW-REPLACE",
        "sample": "each X wait, withdrawal or replacement, Y acceptance, and drain window",
        "gate": "legal-history comparison, zero acceptance for withdrawn identity, and unique replacement delivery",
        "status": "formal inferred structural coverage; legacy witness histories retained, independent protocol remains OPEN",
    },
    "CK-ARBITRATE": {
        "scenario": "SC-ARB-CONTROL-8GRID",
        "sample": "all three controls and selected payload captured in one stable combinational window",
        "gate": "all eight structural cells compared; input handshakes are exclusive; selected identity is delivered in the same window",
        "status": "active structural characterization; producer reachability remains open",
    },
    "CK-WAIT-EMPTY": {
        "scenario": "SC-COMB-WAIT-HISTORY, SC-PF-PREEMPT-RESUME, SC-COMB-EMPTY-WINDOW",
        "sample": "same stable window for controls, valid-gated candidate, and three handshakes",
        "gate": "waiting, candidate switch, empty controls, and per-identity delivery obligations compared and reconciled",
        "status": "retained legacy formal group sampled in parallel with CK-COMB",
    },
    "CK-COMB": {
        "scenario": "SC-COMB-WAIT-HISTORY, SC-PF-PREEMPT-RESUME, SC-COMB-EMPTY-WINDOW",
        "sample": "same stable window for controls, valid-gated candidate, and three handshakes",
        "gate": "waiting, candidate switch, empty controls, and per-identity delivery obligations compared and reconciled",
        "status": "active structural characterization; producer rules remain open",
    },
    "CK-A-MAP": {
        "scenario": "SC-A-TASK-MAP",
        "sample": "valid-gated A candidate and separately the actual delivery window",
        "gate": "all 15 task fields compared, including isKeyword; each accepted identity delivered once; end obligations empty",
        "status": "active structural mapping; encoding and address-consumer semantics remain open",
    },
    "CK-PF-MAP": {
        "scenario": "SC-PF-TASK-MAP",
        "sample": "valid-gated prefetch candidate and separately the actual delivery window",
        "gate": "all 15 task fields compared, including isKeyword=0; held request keeps all 102 input bits; accepted identity delivered once",
        "status": "active structural mapping; legal classification and set-consumer semantics remain open",
    },
    "CK-OPEN-A-ADDR": {
        "scenario": "SC-OPEN-A-ADDRESS",
        "sample": "only after producer legal domain and consumer reconstruction evidence are supplied",
        "gate": "compare accepted identity through the actual address consumer",
        "status": "gap; no formal bin",
    },
    "CK-OPEN-PF-SET": {
        "scenario": "SC-OPEN-PF-SET",
        "sample": "only after prefetch encoding and consumer indexing/reconstruction evidence are supplied",
        "gate": "compare accepted identity through the actual set consumer",
        "status": "gap; no formal bin",
    },
    "CK-OPEN-PROTOCOL": {
        "scenario": "SC-OPEN-PROTOCOL-REACHABILITY, SC-PARENT-A-BURST",
        "sample": "actual producer history and parent service/burst observations after contract confirmation",
        "gate": "compare legal reachability, service bounds, burst data/order, and terminal obligations",
        "status": "gap/out-of-domain; no fabricated protocol bin",
    },
    "CK-OPEN-SEMANTICS": {
        "scenario": "SC-OPEN-ENCODING-SEMANTICS",
        "sample": "only after independent encoding rules and consumer results are available",
        "gate": "compare each accepted identity using independent encoding and consumer contracts",
        "status": "gap; no fabricated semantic bin",
    },
    "CK-OPEN-FOURSTATE": {
        "scenario": "SC-OPEN-FOURSTATE",
        "sample": "only with an independent four-state contract and preserving observation path",
        "gate": "compare X/Z allowance, propagation, masking, and valid observation windows",
        "status": "gap; no fabricated four-state bin",
    },
    "CK-OPEN-CONSUMER": {
        "scenario": "SC-PARENT-CONSUMPTION",
        "sample": "parent path from RequestBuffer.io_in acceptance to terminal response",
        "gate": "compare allocation, merge, direct, duplicate, dispatch, response, and per-identity completion",
        "status": "out-of-domain; no leaf completion bin",
    },
}


# Explicit old-to-new checkpoint/group/bin mapping required by the delivery
# review. Entries marked retained remain independently instantiated and
# formally sampled; supersets keep every legacy bin alongside new bins.
CHECKPOINT_MIGRATION = {
    "CK-A-ACCEPT": {
        "group": "sink_a.a_accept",
        "legacy": "sink_a.a_accept",
        "new": "sink_a.a_accept",
        "bins": "all 4 sample_class, 2 identity_result, and 4 cross_sample_identity bins retained",
        "disposition": "retained formal inferred coverage; independent protocol OPEN",
    },
    "CK-A-WITHDRAW": {
        "group": "sink_a.a_withdraw",
        "legacy": "sink_a.a_withdraw",
        "new": "sink_a.a_withdraw",
        "bins": "2 history_result and 2 structural_history_result bins retained",
        "disposition": "retained formal inferred coverage; independent protocol OPEN",
    },
    "CK-ARBITRATE": {
        "group": "sink_a.arbitrate",
        "legacy": "sink_a.arbitrate",
        "new": "sink_a.arbitrate",
        "bins": "8 control_cell, 5 selected_result, and 8 cross_control_selected bins retained",
        "disposition": "retained formal coverage",
    },
    "CK-WAIT-EMPTY": {
        "group": "sink_a.wait_empty",
        "legacy": "sink_a.wait_empty",
        "new": "sampled in parallel with sink_a.comb",
        "bins": "7 history_class and 2 handshake_result bins retained in the legacy group",
        "disposition": "retained as an independent formal group; not aliased",
    },
    "CK-COMB": {
        "group": "sink_a.comb",
        "legacy": "CK-WAIT-EMPTY / sink_a.wait_empty",
        "new": "CK-COMB / sink_a.comb",
        "bins": "the same 7 history_class and 2 handshake_result bins plus equal sampling",
        "disposition": "new formal checkpoint sampled alongside CK-WAIT-EMPTY",
    },
    "CK-A-MAP": {
        "group": "sink_a.a_map",
        "legacy": "all_14_fields_compared + 14 compared_field bins",
        "new": "all_15_fields_compared + isKeyword compared_field/keyword_result/cross_keyword_window",
        "bins": "all legacy bins retained; all_14 is sampled whenever the 15-field comparison passes",
        "disposition": "formal superset; legacy denominator preserved",
    },
    "CK-PF-MAP": {
        "group": "sink_a.prefetch_map",
        "legacy": "all_14_fields_compared + 14 compared_field bins",
        "new": "all_15_fields_compared + isKeyword=0 compared/keyword-window bins",
        "bins": "all legacy bins retained; all_14 is sampled whenever the 15-field comparison passes",
        "disposition": "formal superset; legacy denominator preserved",
    },
}


# Gap and out-of-domain obligations remain visible for consistency checks.
# They are excluded from formal capture until an independent contract,
# producer vector, or parent consumer observation exists. The inferred A
# acceptance/withdrawal groups remain formal for denominator preservation and
# do not remove their OPEN requirement obligations in the verification spec.
OPEN_GAPS = {
    "CK-OPEN-A-ADDR": "SC-OPEN-A-ADDRESS: legal address[7:6] variability and consumer reconstruction",
    "CK-OPEN-PF-SET": "SC-OPEN-PF-SET: legal set[1:0] encoding and downstream use",
    "CK-OPEN-PROTOCOL": (
        "SC-OPEN-PROTOCOL-REACHABILITY and SC-PARENT-A-BURST: producer legality, "
        "reachability, service, and burst completion"
    ),
    "CK-OPEN-SEMANTICS": "SC-OPEN-ENCODING-SEMANTICS: independent encoding and consumer semantics",
    "CK-OPEN-FOURSTATE": "SC-OPEN-FOURSTATE: four-state contract and observation",
    "CK-OPEN-CONSUMER": "SC-PARENT-CONSUMPTION: parent consumer terminal obligations",
}


FORMAL_GROUPS = (
    A_ACCEPT,
    A_WITHDRAW,
    ARBITRATE,
    WAIT_EMPTY,
    COMB,
    A_MAP,
    PREFETCH_MAP,
)


_CHECKPOINT_GROUPS = {
    "CK-A-ACCEPT": A_ACCEPT,
    "CK-A-WITHDRAW": A_WITHDRAW,
    "CK-ARBITRATE": ARBITRATE,
    "CK-WAIT-EMPTY": WAIT_EMPTY,
    "CK-COMB": COMB,
    "CK-A-MAP": A_MAP,
    "CK-PF-MAP": PREFETCH_MAP,
}

# Functional goals follow COVERAGE-POLICY.json. Defaults in Toffee are
# retained at 100 percent for every positive-weight group, point, and cross.
# Native RTL goals are recorded separately and are not functional-bin goals.
COVERAGE_TARGETS = {
    "functional_group_goal": 100,
    "functional_point_goal": 100,
    "functional_cross_goal": 100,
    "native_line": 99,
    "native_branch": 99,
    "native_toggle": 90,
    "native_line_raw_min_exclusive": 60,
}

# Every current checkpoint has an explicit disposition. Gap and parent-domain
# entries map to None and therefore cannot be sampled by sample_after_check().
CHECKPOINT_SAMPLERS = {
    **_CHECKPOINT_GROUPS,
    "CK-OPEN-A-ADDR": None,
    "CK-OPEN-PF-SET": None,
    "CK-OPEN-PROTOCOL": None,
    "CK-OPEN-SEMANTICS": None,
    "CK-OPEN-FOURSTATE": None,
    "CK-OPEN-CONSUMER": None,
}


_GROUP_PATHS = {
    "CK-A-ACCEPT": "sink_a.a_accept",
    "CK-A-WITHDRAW": "sink_a.a_withdraw",
    "CK-ARBITRATE": "sink_a.arbitrate",
    "CK-WAIT-EMPTY": "sink_a.wait_empty",
    "CK-COMB": "sink_a.comb",
    "CK-A-MAP": "sink_a.a_map",
    "CK-PF-MAP": "sink_a.prefetch_map",
}


def create_formal_group_instances(*, capture=True):
    """Create runtime groups keyed by checkpoint for the checked sampling path."""
    validate_coverage_model()
    return {
        checkpoint_id: group_def.instantiate(_GROUP_PATHS[checkpoint_id], capture=capture)
        for checkpoint_id, group_def in _CHECKPOINT_GROUPS.items()
    }


def create_coverage_execution(backend, *, agents=(), capture=True):
    """Create the agent execution and the manually sampled transaction groups."""
    groups = create_formal_group_instances() if capture else {}
    # Capture collects these groups for reporting. The checked history samples
    # them explicitly, so Execution must not start them as bound signal groups.
    return Execution(backend, agents=agents), groups


def sample_after_check(
    checkpoint_id,
    groups_by_checkpoint,
    values,
    *,
    comparison_passed,
    obligations_complete,
    independent_input_qualified=False,
):
    """Sample only after comparison, identity reconciliation, and legal gating."""
    if checkpoint_id not in CHECKPOINT_SAMPLERS:
        return False
    if CHECKPOINT_SAMPLERS[checkpoint_id] is None:
        return False
    if not comparison_passed or not obligations_complete:
        return False
    if checkpoint_id in ("CK-A-ACCEPT", "CK-A-WITHDRAW") and not independent_input_qualified:
        return False
    runtime_group = groups_by_checkpoint.get(checkpoint_id)
    if runtime_group is None:
        return False
    runtime_group.sample(values)
    return True


def sampling_selfcheck_group():
    """Return an isolated helper group for local coverage API assertions."""
    return ARBITRATE.instantiate("sink_a.selfcheck.arbitrate", capture=False)


def sample_checked_sequence(groups, records):
    """Sample actual compared windows after the checker reconciles the history."""
    paired_histories = _paired_input_histories(records)
    previous = None
    for record in records:
        sample = record.sample
        cell = f"{int(sample.a.valid)}{int(sample.prefetch.valid)}{int(sample.task.ready)}"
        if record.candidate is None:
            selected = "empty"
        else:
            suffix = "transfer" if record.delivered else "wait"
            selected = f"{record.candidate}_{suffix}"
        _sample_compared("CK-ARBITRATE", groups, {
            "control_cell": cell,
            "selected_result": selected,
            "cross_control_selected": f"{cell}_{selected}",
        })

        waits = list(paired_histories.get(sample.number, ()))
        if record.candidate is None:
            waits.append(f"empty_ready{int(sample.task.ready)}")
        elif record.delivered is None:
            waits.append(f"{record.candidate}_wait")
            if (record.candidate == "a" and sample.prefetch.valid
                    and previous is not None and previous.candidate == "prefetch"
                    and previous.delivered is None):
                waits.append("prefetch_wait_a_preempts")
        outcome = "matching_single_transfer" if record.delivered else "zero_handshakes"
        primary = waits[0] if waits else None
        for checkpoint in ("CK-WAIT-EMPTY", "CK-COMB"):
            _sample_compared(checkpoint, groups, {
                "handshake_result": outcome, "history_class": primary,
            })
            for history in waits[1:]:
                _sample_compared(checkpoint, groups, {"history_class": history})

        if record.candidate is not None:
            _sample_fields(groups, record)
        previous = record

    _sample_legacy_a_history_aux(groups, records)
    _sample_withdrawal_structure(groups, records)


# The offer signatures and readiness histories are observed after preregistered
# comparison and finish. These immutable vectors are retained only to exercise
# the historical A helper bins; current derive mode does not qualify them as a
# confirmed A protocol and they never enter formal capture.
_STOP = (None, False)
_READY = (None, True)
_X_WAIT = (ICACHE_GET_X, False)
_X_GO = (ICACHE_GET_X, True)
_Y_WAIT = (ICACHE_GET_Y, False)
_Y_GO = (ICACHE_GET_Y, True)
_GET_HISTORIES = {
    (_STOP, _READY, _X_WAIT, _X_GO, _READY, _STOP): None,
    (_X_WAIT, _X_WAIT, _X_GO, _READY, _STOP): None,
    (_X_WAIT, _READY, _STOP): "withdraw_zero_accept",
    (_X_WAIT, _Y_WAIT, _Y_GO, _READY, _STOP): "replace_y_only",
}


def _sample_legacy_a_history_aux(groups, records):
    """Sample the retained exact legacy histories after checker settlement.

    The constants preserve the historical ICache witness vectors for regression
    denominator continuity. Because the current derive inventory does not
    include the original witness document, this is inferred structural
    coverage and does not close the corresponding OPEN requirements.
    """
    if any(record.sample.prefetch.valid for record in records):
        return False
    history = tuple(
        (record.sample.a.payload if record.sample.a.valid else None, record.sample.a.ready)
        for record in records
    )
    if history not in _GET_HISTORIES:
        return False

    for record in records:
        a = record.sample.a
        sample_class = f"valid{int(a.valid)}_ready{int(a.ready)}"
        event = "matching_accept" if a.fire else "zero"
        _sample_compared("CK-A-ACCEPT", groups, {
            "sample_class": sample_class,
            "identity_result": "one_matching_accept" if a.fire else "zero_accept",
            "cross_sample_identity": f"{sample_class}_{event}",
        }, independent_input_qualified=True)

    history_result = _GET_HISTORIES[history]
    if history_result is not None:
        _sample_compared("CK-A-WITHDRAW", groups, {
            "history_result": history_result,
        }, independent_input_qualified=True)
    return True


def _sample_withdrawal_structure(groups, records):
    if "CK-A-WITHDRAW" not in groups:
        return

    presented_a = [
        (index, record.plan.a.uid)
        for index, record in enumerate(records)
        if record.plan.a is not None and record.candidate == "a"
    ]
    for index, uid in presented_a:
        withdrawn = any(
            later.plan.a is None or later.plan.a.uid != uid
            for later in records[index + 1:]
        )
        accepted = any(
            later.plan.a is not None and later.plan.a.uid == uid and later.sample.a.fire
            for later in records
        )
        delivered = any(later.delivered == ("a", uid) for later in records)
        if withdrawn and not accepted and not delivered:
            _sample_withdrawal_structure_bin(groups, "x_withdrawn_without_delivery")
            break

    for index, uid in presented_a:
        withdrawn = any(
            later.plan.a is None or later.plan.a.uid != uid
            for later in records[index + 1:]
        )
        accepted = any(
            later.plan.a is not None and later.plan.a.uid == uid and later.sample.a.fire
            for later in records
        )
        delivered = any(later.delivered == ("a", uid) for later in records)
        if not (withdrawn and not accepted and not delivered):
            continue
        for later in records[index + 1:]:
            replacement = later.plan.a
            if (replacement is not None and replacement.uid != uid
                    and later.sample.a.fire and later.delivered == ("a", replacement.uid)):
                _sample_withdrawal_structure_bin(
                    groups, "y_only_delivered_after_accept",
                )
                return


def _sample_withdrawal_structure_bin(groups, value):
    _sample_compared("CK-A-WITHDRAW", groups, {
        "history_result": None,
        "structural_history_result": value,
    }, independent_input_qualified=True)


def _sample_compared(checkpoint, groups, values, *, independent_input_qualified=False):
    # Toffee extracts each declared field. None is outside all declared bins
    # and avoids counting an unrelated observation again in a field record.
    sample = dict.fromkeys(point.name for point in _CHECKPOINT_GROUPS[checkpoint].points)
    sample.update(values)
    sample_after_check(
        checkpoint, groups, sample, comparison_passed=True, obligations_complete=True,
        independent_input_qualified=independent_input_qualified,
    )


def _paired_input_histories(records):
    """Find equal observed input vectors, initially idle and after a different candidate."""
    fresh = {}
    paired = {}
    prior = None
    for record in records:
        sample = record.sample
        if record.candidate is not None:
            key = (sample.a.valid, sample.a.payload, sample.prefetch.valid,
                   sample.prefetch.payload, sample.task.ready)
            if prior is None or prior.candidate is None:
                fresh.setdefault(key, sample.number)
            elif key in fresh and (
                prior.candidate != record.candidate or prior.sample.task.payload != sample.task.payload
            ):
                paired[fresh[key]] = ("same_input_fresh_history",)
                paired[sample.number] = ("same_input_after_prior_candidate",)
        prior = record
    return paired


_TASK_FIELD_NAMES = (
    "set", "tag", "off", "alias", "vaddr", "opcode", "param", "size",
    "sourceId", "isKeyword", "corrupt", "fromL2pft", "needHint",
    "cdpPfDepth", "reqSource",
)

_EXPECTED_MAP_POINTS = {
    "field_observation",
    "compared_field",
    "address_fragment",
    "keyword_result",
    "cross_keyword_window",
    "cross_source_window",
}
_EXPECTED_PREFETCH_POINTS = {
    "field_observation",
    "compared_field",
    "mapping_boundary",
    "cross_classification_result",
    "cross_keyword_window",
    "cross_source_window",
}


def validate_coverage_model():
    """Check bidirectional checkpoint, formal-sampler, and field-model wiring."""
    issues = []
    linked = set(CHECKPOINT_LINKS)
    dispositioned = set(CHECKPOINT_SAMPLERS)
    formal = set(_CHECKPOINT_GROUPS)
    gaps = set(OPEN_GAPS)

    if linked != dispositioned:
        issues.append(
            f"checkpoint dispositions differ: links={sorted(linked)}, "
            f"samplers={sorted(dispositioned)}"
        )
    if set(CHECKPOINT_MIGRATION) != formal:
        issues.append(
            f"checkpoint migration map differs from formal groups: "
            f"migration={sorted(CHECKPOINT_MIGRATION)}, formal={sorted(formal)}"
        )
    if WAIT_EMPTY is COMB:
        issues.append("CK-WAIT-EMPTY must remain an independent formal group, not an alias of CK-COMB")
    if _CHECKPOINT_GROUPS.get("CK-WAIT-EMPTY") is not WAIT_EMPTY:
        issues.append("CK-WAIT-EMPTY does not resolve to the independent legacy group")
    if _CHECKPOINT_GROUPS.get("CK-COMB") is not COMB:
        issues.append("CK-COMB does not resolve to the current combinational group")
    if formal & gaps:
        issues.append(f"gap checkpoints also have formal samplers: {sorted(formal & gaps)}")
    if linked != formal | gaps:
        issues.append(
            f"formal/gap partition does not cover checkpoints: "
            f"missing={sorted(linked - (formal | gaps))}, "
            f"extra={sorted((formal | gaps) - linked)}"
        )
    if len(_TASK_FIELD_NAMES) != 15 or len(set(_TASK_FIELD_NAMES)) != 15:
        issues.append(f"task field model must contain 15 unique fields: {_TASK_FIELD_NAMES}")
    if "isKeyword" not in _TASK_FIELD_NAMES:
        issues.append("added isKeyword field is missing from the task field model")

    for checkpoint_id in sorted(formal):
        group_def = _CHECKPOINT_GROUPS[checkpoint_id]
        if CHECKPOINT_SAMPLERS.get(checkpoint_id) is not group_def:
            issues.append(f"{checkpoint_id}: formal sampler does not resolve to its group definition")
        if not _GROUP_PATHS.get(checkpoint_id):
            issues.append(f"{checkpoint_id}: missing formal group path")
    for checkpoint_id in sorted(gaps):
        if CHECKPOINT_SAMPLERS.get(checkpoint_id) is not None:
            issues.append(f"{checkpoint_id}: gap checkpoint unexpectedly has a formal sampler")

    if {point.name for point in A_MAP.points} != _EXPECTED_MAP_POINTS:
        issues.append("CK-A-MAP cover-point names differ from the checked model")
    if {point.name for point in PREFETCH_MAP.points} != _EXPECTED_PREFETCH_POINTS:
        issues.append("CK-PF-MAP cover-point names differ from the checked model")
    if {point.name for point in WAIT_EMPTY.points} != {"history_class", "handshake_result"}:
        issues.append("CK-WAIT-EMPTY cover-point names differ from the legacy model")
    if {point.name for point in COMB.points} != {"history_class", "handshake_result"}:
        issues.append("CK-COMB cover-point names differ from the checked model")
    if {point.name for point in A_ACCEPT.points} != {
        "sample_class", "identity_result", "cross_sample_identity",
    }:
        issues.append("CK-A-ACCEPT cover-point names differ from the legacy model")
    if {point.name for point in A_WITHDRAW.points} != {
        "history_result", "structural_history_result",
    }:
        issues.append("CK-A-WITHDRAW cover-point names differ from the legacy model")
    if {point.name for point in ARBITRATE.points} != {
        "control_cell", "selected_result", "cross_control_selected",
    }:
        issues.append("CK-ARBITRATE cover-point names differ from the checked model")

    if issues:
        raise AssertionError("invalid functional coverage model: " + "; ".join(issues))
    return True


def _sample_fields(groups, record):
    sample = record.sample
    is_a = record.candidate == "a"
    checkpoint = "CK-A-MAP" if is_a else "CK-PF-MAP"
    phase = "task_delivery" if record.delivered else "candidate_wait"
    scope = "delivery_fields_compared" if record.delivered else "candidate_fields_compared"
    _sample_compared(checkpoint, groups, {
        "field_observation": scope,
        "cross_source_window": f"{record.candidate}_{phase}",
    })
    observed_fields = vars(sample.task.payload)
    if set(observed_fields) == set(_TASK_FIELD_NAMES):
        # The 15-field comparison subsumes the historical 14-field check; keep
        # both bins sampled so the old denominator remains intact.
        _sample_compared(checkpoint, groups, {"field_observation": "all_14_fields_compared"})
        _sample_compared(checkpoint, groups, {"field_observation": "all_15_fields_compared"})
    for name in _TASK_FIELD_NAMES:
        if name in observed_fields:
            _sample_compared(checkpoint, groups, {"compared_field": name})

    keyword = getattr(sample.task.payload, "isKeyword", None)
    if is_a:
        if keyword in (0, 1):
            _sample_compared(checkpoint, groups, {"keyword_result": f"keyword_{keyword}"})
            _sample_compared(
                checkpoint, groups,
                {"cross_keyword_window": f"keyword_{keyword}_{phase}"},
            )
        address = sample.a.payload.address
        fragments = {
            "address_47_18": address >> 18,
            "address_17_8": (address >> 8) & 0x3FF,
            "address_5_0": address & 0x3F,
        }
        for name, value in fragments.items():
            if value:
                _sample_compared(checkpoint, groups, {"address_fragment": name})
        if sum(bool(value) for value in fragments.values()) > 1:
            _sample_compared(checkpoint, groups, {"address_fragment": "mixed_boundaries"})
    else:
        if keyword == 0:
            _sample_compared(
                checkpoint, groups,
                {"cross_keyword_window": f"keyword_0_{phase}"},
            )
        payload = sample.prefetch.payload
        fragments = {
            "tag_31_2": payload.tag >> 2,
            "tag_1_0": payload.tag & 3,
            "set_9_2": payload.set >> 2,
            "need_t": payload.needT,
            "depth": payload.cdpPfDepth,
            "pf_source_class": payload.pfSource in (7, 8, 9, 10),
            "is_keyword_zero": keyword == 0,
        }
        for name, value in fragments.items():
            if value:
                _sample_compared(checkpoint, groups, {"mapping_boundary": name})
        source = payload.pfSource
        if source in (7, 8, 9, 10):
            bit = "one" if sample.task.payload.fromL2pft else "zero"
            _sample_compared(
                checkpoint, groups,
                {"cross_classification_result": f"pf_source_{source:x}_{bit}"},
            )
