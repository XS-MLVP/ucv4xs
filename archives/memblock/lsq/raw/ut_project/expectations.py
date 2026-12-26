"""Independent expected criteria for LoadQueueRAW basic API tests.

Every expectation here is derived only from the input transactions supplied by
the test (QueryRequest / StoreRequest) and the inferred rules recorded in
`docs/spec/verification/LoadQueueRAW.md`.  Nothing in this module reads DUT
outputs, DUT internal state or the RTL implementation to construct expected
values.

The verification specification has no startup-confirmed producer contract
(`document_mode=derive`, `documents={}`), so these criteria remain inferred
candidates.  They are intentionally simple fixed answers/properties for the
minimal legal transaction, sufficient for the later basic API functional tests
without requiring the optional reference-model stage.
"""

from __future__ import annotations

from dataclasses import dataclass

from transactions import QueryRequest, StoreRequest


def expected_rollback_none() -> dict[str, int]:
    """Expected rollback mapping when a port has no valid violation."""

    return {"valid": 0}


def expected_rollback_from_inputs(
    query: QueryRequest, store: StoreRequest
) -> dict[str, int]:
    """Expected rollback fields for the minimal matching query/store pair.

    The load identity comes from the accepted QueryRequest and the store
    metadata from the sampled StoreRequest.  The comparison fields match the
    exported rollback port only (see design spec OBS-ROLLBACK-LOAD-ID and
    OBS-ROLLBACK-STORE-ID).
    """

    if not isinstance(query, QueryRequest):
        raise TypeError(f"query must be QueryRequest, got {type(query).__name__}")
    if not isinstance(store, StoreRequest):
        raise TypeError(f"store must be StoreRequest, got {type(store).__name__}")
    return {
        "valid": 1,
        "ftqIdx_flag": query.ftq_ptr.flag,
        "ftqIdx_value": query.ftq_ptr.value,
        "ftqOffset": query.ftq_offset,
        "isRVC": query.is_rvc,
        "robIdx_flag": query.rob_idx.flag,
        "robIdx_value": query.rob_idx.value,
        "robIdx_isFormer": query.rob_idx.isFormer,
        "stFtqIdx_flag": store.ftq_ptr.flag,
        "stFtqIdx_value": store.ftq_ptr.value,
        "stFtqOffset": store.ftq_offset,
        "stIsRVC": store.is_rvc,
    }


def expected_mdp_train_none() -> dict[str, int]:
    """Expected mdpTrain mapping when neither rollback port is valid."""

    return {"valid": 0}


def expected_mdp_train_from_inputs(
    query: QueryRequest, store: StoreRequest
) -> dict[str, int]:
    """Expected mdpTrain fields when only port 0 carries the minimal violation.

    The exported mdpTrain payload projects the load/store fields listed in
    design spec OBS-MDPTRAIN-ID; robIdx and FTQ flag bits are not exported and
    are not compared.
    """

    if not isinstance(query, QueryRequest):
        raise TypeError(f"query must be QueryRequest, got {type(query).__name__}")
    if not isinstance(store, StoreRequest):
        raise TypeError(f"store must be StoreRequest, got {type(store).__name__}")
    return {
        "valid": 1,
        "ftqIdx_value": query.ftq_ptr.value,
        "ftqOffset": query.ftq_offset,
        "isRVC": query.is_rvc,
        "stFtqIdx_value": store.ftq_ptr.value,
        "stFtqOffset": store.ftq_offset,
        "stIsRVC": store.is_rvc,
    }


@dataclass(frozen=True)
class MinimalApiExpectation:
    """Complete independent criterion set for the minimal single-port API case.

    Preconditions: after reset with an empty SQ pointer, one legal query is
    accepted on lane 0, then one legal older store is sampled on port 0 with no
    redirect, revoke or tlbMiss interference.  The exact response phase is not
    asserted here because RAW-PIPELINE N+2 remains inferred; callers bound the
    response observation window instead of hard-coding a phase.
    """

    query_accepted: bool
    rollback_port0: dict[str, int]
    rollback_port1: dict[str, int]
    mdp_train: dict[str, int]


def minimal_api_expectation(
    query: QueryRequest, store: StoreRequest
) -> MinimalApiExpectation:
    """Build the minimal legal transaction criteria from input history."""

    return MinimalApiExpectation(
        query_accepted=True,
        rollback_port0=expected_rollback_from_inputs(query, store),
        rollback_port1=expected_rollback_none(),
        mdp_train=expected_mdp_train_from_inputs(query, store),
    )


# ---------------------------------------------------------------------------
# Independent ordering / matching oracle for multi-load scenarios
# ---------------------------------------------------------------------------


def rob_is_before_slot(left, right) -> bool:
    """Candidate inferred RobPtr.isBeforeSlot over the 8-bit + flag ring.

    Same flag: smaller value is older.  Different flag: the value comparison is
    inverted so the 9-bit ring wraps at 256 entries.  Same-slot former/latter
    ordering is not part of the slot comparison.
    """

    if left.flag == right.flag:
        return left.value < right.value
    return left.value >= right.value


def rob_is_older(left, right) -> bool:
    """True iff left is older than right including former/latter."""

    if rob_is_before_slot(left, right):
        return True
    if rob_is_before_slot(right, left):
        return False
    # Same ROB slot: isFormer=1 is the earlier (former) half.
    return left.isFormer == 1 and right.isFormer == 0


def redirect_flushes(load_rob, redirect) -> bool:
    """Candidate inferred robIdx.needFlush(redirect) rule from generated RTL.

    Different ROB slots follow the same wrap-ring order as rob_is_before_slot
    (redirect older than load).  Same-slot former/latter cases additionally
    flush the latter half when redirect targets the former half, and level=1
    flushes the same slot+former half (flushSelf).
    """

    if redirect is None:
        return False
    if load_rob.flag == redirect.rob_idx.flag and load_rob.value == redirect.rob_idx.value:
        if redirect.level == 1 and load_rob.isFormer == redirect.rob_idx.isFormer:
            return True
        return load_rob.isFormer == 0 and redirect.rob_idx.isFormer == 1
    return rob_is_before_slot(redirect.rob_idx, load_rob)


def partial_paddr_match(load_paddr: int, store_paddr: int, wlineflag: int) -> bool:
    """Candidate partial-address match for wlineflag=0 (word) or =1 (line)."""

    load_partial = (load_paddr >> 4) & 0xFFFFFF
    store_partial = (store_paddr >> 4) & 0xFFFFFF
    if (load_partial >> 2) != (store_partial >> 2):
        return False
    if wlineflag == 1:
        return True
    return (load_partial & 0x3) == (store_partial & 0x3)


def mask_overlap(load_mask: int, store_mask: int) -> bool:
    return (load_mask & store_mask) != 0


def select_oldest_violation(loads, store):
    """Return the oldest younger matching dataValid load for store, or None.

    Filtering and selection use only the input transactions: younger than the
    store by ROB age, dataValid=1, address/mask match, and oldest ROB age among
    the matching candidates.  No DUT outputs are consulted.
    """

    matching = [
        load
        for load in loads
        if load.data_valid == 1
        and rob_is_older(store.rob_idx, load.rob_idx)
        and partial_paddr_match(load.paddr, store.paddr, store.wlineflag)
        and mask_overlap(load.mask, store.mask)
    ]
    if not matching:
        return None
    oldest = matching[0]
    for candidate in matching[1:]:
        if rob_is_older(candidate.rob_idx, oldest.rob_idx):
            oldest = candidate
    return oldest


def expected_mdp_train_for_valid_ports(valid_ports) -> dict[str, int]:
    """Expected mdpTrain mapping mapping port -> (load, store) for valid ports.

    Empty mapping means valid=0.  With two valid ports the oldest load is
    selected; equal-age results prefer port 0.  Only exported mdpTrain fields
    are included by \`expected_mdp_train_from_inputs\`.
    """

    if not valid_ports:
        return expected_mdp_train_none()
    if len(valid_ports) == 1:
        query, store = next(iter(valid_ports.values()))
        return expected_mdp_train_from_inputs(query, store)
    query0, store0 = valid_ports[0]
    query1, store1 = valid_ports[1]
    if rob_is_older(query1.rob_idx, query0.rob_idx):
        return expected_mdp_train_from_inputs(query1, store1)
    return expected_mdp_train_from_inputs(query0, store0)
