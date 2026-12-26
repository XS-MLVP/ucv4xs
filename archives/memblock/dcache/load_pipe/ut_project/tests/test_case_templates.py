"""Per-scenario test-case template registry for the LoadPipe UT project.

Stage 13 (create_test_case_templates) verifies that every active scenario in
`ut_project/docs/spec/verification/LoadPipe.md` has a meaningful test entry
on the registered test path (`ut_project/tests`), linked to its real scenario
ID, with legal stimulus, independent expected values and a completion
obligation.  All 14 active scenarios were already implemented as real native
DUT transaction tests in `tests/test_basic_api.py` during stage 12; this
module records the verified bidirectional mapping instead of rewriting or
duplicating those correct implementations.  No placeholder `assert False`
template is created because no active scenario is left unimplemented.

The two deferred scenarios (LP-SC-KILL-S2 and LP-SC-RESET) stay without a
test entry: their contracts are open (OBS-008/OBS-009) and are not in the
execution pass scope.

``__test__ = False`` keeps pytest from collecting this registry module as
a test module; scenario association lives on the real tests in
`tests/test_basic_api.py` via `@pytest.mark.scenario(...)`.
"""

__test__ = False

# scenario id -> verified traceability record.
# test_nodeid points at the real entry in tests/test_basic_api.py; the
# checker independently compares every active S0/S1/S2/S3 window through the
# single monitor snapshot stream and settles each accepted UID in env.finish.
SCENARIO_TEMPLATES = {
    "LP-SC-PIPE-SINGLE": {
        "requirement": "LP-REQ-001",
        "test_nodeid": (
            "tests/test_basic_api.py::"
            "test_pipe_single_first_response_and_settlement"
        ),
        "status": "implemented",
        "stimulus": (
            "One legal non-kill LSU request after reset release "
            "(vaddr=0x000123456740, way1 hit, mask=0x00F0); S1 tag/meta "
            "response on the next cycle and S2 bank data on the following "
            "cycle, with s1_kill=s2_kill=0."
        ),
        "expected": (
            "S0 idx=0x9D via independent get_dcache_idx(modeId=1) model, "
            "mtrack S0 valid/vaddr; S1 way_en=0x2, bankMask=0x0C, addr/"
            "addr_dup and lqIdx; S2 resp.miss=0 with packed bank7..bank0 "
            "data, mtrack way=0x2, miss_req_valid=0, S3 delayed flags=0."
        ),
        "completion": (
            "Compare S0/S1/S2/S3 windows and settle exactly one accepted "
            "UID; finish ledger offered=accepted=completed=1, outstanding=0."
        ),
    },
    "LP-SC-PIPE-STREAM": {
        "requirement": "LP-REQ-001",
        "test_nodeid": (
            "tests/test_basic_api.py::"
            "test_pipe_stream_ready_gating_gap_and_back_to_back"
        ),
        "status": "implemented",
        "stimulus": (
            "tag_read_ready=0 then 1 gated request, a two-or-more-cycle gap "
            "request, a one-cycle-gap pair of accepts via explicit aligned "
            "plans, and two back-to-back requests sharing S1 response/paddr; "
            "distinguishable bank data per request."
        ),
        "expected": (
            "Acceptance only on req_valid&&req_ready rising edge; no read/"
            "response on ready=0; each accepted request appears once in its "
            "own aligned S1/S2 window with its own data, no loss or alias."
        ),
        "completion": (
            "All six accepted UIDs compared and settled; finish ledger "
            "offered=accepted=completed=6, outstanding=0."
        ),
    },
    "LP-SC-ADDR-MAP": {
        "requirement": "LP-REQ-002",
        "test_nodeid": (
            "tests/test_basic_api.py::"
            "test_addr_map_miss_fields_match_independent_address_model"
        ),
        "status": "implemented",
        "stimulus": (
            "Legal miss request with duplicate paddr inputs and MissQueue "
            "confirmation on S2; distinguish vaddr/vaddr_dup, set/tag/"
            "offset and load128Req=0."
        ),
        "expected": (
            "S0 meta/tag idx=0x9D; S1 bank addr/addr_dup/bankMask and "
            "query vaddr/paddr from independent address model; S2 miss_req "
            "valid with 64B-aligned addr, vaddr/vaddrAlias/vaddrSet, "
            "coh_state/id/isBtoT/occupy_way/cancel/isSpecMiss."
        ),
        "completion": (
            "Compare all exported address and miss fields for the request; "
            "finish ledger accepted=completed=1, outstanding=0. vaddrSet "
            "source and hash-detail gaps stay documented."
        ),
    },
    "LP-SC-ADDR-BOUNDARY": {
        "requirement": "LP-REQ-002",
        "test_nodeid": (
            "tests/test_basic_api.py::"
            "test_addr_boundary_set_hash_and_duplicate_addresses"
        ),
        "status": "implemented",
        "stimulus": (
            "Legal boundary samples covering 8-bit set index 0/255 and "
            "neighbors, vaddr[11:6] changes, vaddr[47:12] hash bits, "
            "vaddr[5:4]=0..3 and page-consistent duplicate paddr inputs."
        ),
        "expected": (
            "Independent model yields distinct idx/addr/addr_dup/miss "
            "fields per sample (e.g. idx 0x00, 0xFE, 0xFF) and one-hot "
            "way_en for each selected way; 64B alignment checked."
        ),
        "completion": (
            "Every selected boundary request compared and settled; finish "
            "ledger accepted=completed=len(cases), outstanding=0. "
            "Out-of-domain unaligned/cross-page inputs not constructed."
        ),
    },
    "LP-SC-HIT-WAY": {
        "requirement": "LP-REQ-003",
        "test_nodeid": (
            "tests/test_basic_api.py::"
            "test_hit_way_one_hot_and_data_patterns"
        ),
        "status": "implemented",
        "stimulus": (
            "Four legal requests matching way0/1/2/3 one at a time with "
            "non-zero coh_state; bank data patterns all-0, all-1, "
            "walking-one and per-bank unique IDs; extra_meta prefetch set "
            "on one sample."
        ),
        "expected": (
            "S1 way_en one-hot for the matching way, bank_read_valid=1; "
            "S2 resp.miss=0, resp.data equals fixed bank0..bank7 128-bit "
            "concatenation, mtrack way matches, no miss_req, S3 clean."
        ),
        "completion": (
            "All four ways and data patterns compared and settled; finish "
            "ledger accepted=completed=4, outstanding=0. ECC/permission "
            "and S2 way_en observation gaps remain documented."
        ),
    },
    "LP-SC-HIT-MISS": {
        "requirement": "LP-REQ-003",
        "test_nodeid": (
            "tests/test_basic_api.py::test_hit_miss_no_match_and_zero_coh"
        ),
        "status": "implemented",
        "stimulus": (
            "Legal request with all four tags non-matching, and a second "
            "request where one way matches tag but coh_state=0; at most "
            "one way matching is preserved."
        ),
        "expected": (
            "S1 way_en=0 for both samples; S2 resp.miss=1, resp.data still "
            "the S2 bank concatenation, miss_req_valid=1 with expected "
            "coh_state/occupy_way, mshr_id follows miss_resp_id, "
            "s2_mq_nack=0 for handled confirmation."
        ),
        "completion": (
            "Compare both no-match and zero-coh samples and settle both; "
            "finish ledger accepted=completed=2, outstanding=0. ECC error "
            "and permission/coh transition domains stay gap/out-of-domain."
        ),
    },
    "LP-SC-MISS-NORMAL": {
        "requirement": "LP-REQ-004",
        "test_nodeid": (
            "tests/test_basic_api.py::test_miss_normal_fields_and_handled_ack"
        ),
        "status": "implemented",
        "stimulus": (
            "S2 miss request with miss_req_ready=1, handled=1, distinct "
            "miss_resp_id, wbq_block_miss_req=0, s2_kill=0 and no spec "
            "grant; MissQueue/WBQ inputs stable on the S2 cycle."
        ),
        "expected": (
            "miss_req_valid=1 with source/cmd/addr/vaddr/vaddrAlias/"
            "vaddrSet/coh_state/id/isBtoT/occupy_way/cancel/isSpecMiss "
            "from independent request/address model; handled=1, "
            "mshr_id=0xA, mq_nack=0, single-cycle miss_req."
        ),
        "completion": (
            "Compare every exported S2 miss field and settle the UID; "
            "finish ledger accepted=completed=1, outstanding=0. Missing "
            "pc/lqIdx/pf_source/merged fields stay gap (OBS-004)."
        ),
    },
    "LP-SC-MISS-BLOCK": {
        "requirement": "LP-REQ-004",
        "test_nodeid": (
            "tests/test_basic_api.py::test_miss_block_control_combinations"
        ),
        "status": "implemented",
        "stimulus": (
            "S2 miss control combinations over miss_req_ready=0/1, "
            "wbq_block_miss_req=0/1, miss_resp_handled=0/1, mshr_full=0/1 "
            "and varying miss_resp_id covering all eight ready/block/mshr "
            "classes, plus a hit control with ready=0, wbq=1."
        ),
        "expected": (
            "mshr_full does not suppress ordinary miss_req_valid; wbq "
            "block keeps valid but forces handled=0 and nack; ready=0 "
            "gives handled=0 and nack with no cross-cycle valid hold; "
            "mshr_id follows same-cycle miss_resp_id; hit control has no "
            "miss or nack."
        ),
        "completion": (
            "All control combinations and hit control compared and "
            "settled; finish ledger accepted=completed=len(controls)+1, "
            "outstanding=0. Replay/id fields stay gap (OBS-002/OBS-004)."
        ),
    },
    "LP-SC-KILL-S1": {
        "requirement": "LP-REQ-005",
        "test_nodeid": (
            "tests/test_basic_api.py::"
            "test_kill_s1_suppresses_s2_and_next_request_completes"
        ),
        "status": "implemented",
        "stimulus": (
            "S1 kill on hit, miss and specmiss-candidate requests, each "
            "followed by an adjacent legal new request; legal array "
            "responses held on the kill cycle."
        ),
        "expected": (
            "Killed request has no valid S2 response/miss_req/mtrack/"
            "wbq_conflict/spec query; ledger marks it cancelled not "
            "completed; adjacent new requests complete normally with "
            "expected miss/data."
        ),
        "completion": (
            "Three killed UIDs and three adjacent new UIDs reconciled; "
            "finish ledger accepted=6, cancelled=3, completed=3, "
            "outstanding=0. Same-cycle banked_data_read.valid side effect "
            "remains OBS-007 gap."
        ),
    },
    "LP-SC-CONFLICT": {
        "requirement": "LP-REQ-006",
        "test_nodeid": (
            "tests/test_basic_api.py::"
            "test_conflict_same_cycle_passthrough_combinations"
        ),
        "status": "implemented",
        "stimulus": (
            "On valid S2 request cycles drive bank_conflict_slow and "
            "rr_bank_conflict_slow through 00/01/10/11; plus an idle no-S2 "
            "cycle with bank_conflict_slow=1 for observation."
        ),
        "expected": (
            "S2 bank_conflict and rr_bank_conflict outputs equal the "
            "same-cycle inputs with no register delay on every valid "
            "window; idle-cycle combinational passthrough is recorded as "
            "OBS-012 boundary, not assumed zero."
        ),
        "completion": (
            "All four combinations compared on valid S2 windows and four "
            "request UIDs settled; idle observation recorded; finish "
            "ledger accepted=completed=4, outstanding=0."
        ),
    },
    "LP-SC-MASK-NORMAL": {
        "requirement": "LP-REQ-007",
        "test_nodeid": (
            "tests/test_basic_api.py::"
            "test_mask_normal_pair_or_shift_and_lqidx"
        ),
        "status": "implemented",
        "stimulus": (
            "Non-prefetch legal requests over the 4x4 cross of mask pair-OR "
            "kind (all-0, single pair OR, all-1, single-bit-in-pair) with "
            "vaddr[5:4]=0..3 shift classes, with varying lqIdx_flag/value."
        ),
        "expected": (
            "16-bit mask pair-ORed to 8 bits then shifted left by "
            "vaddr[5:4]*8 into 32-bit bankMask; lqIdx passthrough; "
            "non-prefetch bank_read_valid=1; addr/addr_dup low 6 bits "
            "follow independent address model; packed response data."
        ),
        "completion": (
            "All mask/offset classes compared and settled; finish ledger "
            "accepted=completed=len(mask_cases), outstanding=0. Bank "
            "ready/valid handshake stays gap (OBS-006)."
        ),
    },
    "LP-SC-MASK-LOAD128": {
        "requirement": "LP-REQ-007",
        "test_nodeid": (
            "tests/test_basic_api.py::"
            "test_mask_load128_contiguous_banks_and_control"
        ),
        "status": "implemented",
        "stimulus": (
            "Legal 16B-aligned load128Req=1 requests over vaddr[5:4]=0..3, "
            "plus a same-address load128Req=0 control with distinguishing "
            "mask."
        ),
        "expected": (
            "load128Req=1 clears addr/addr_dup low 4 bits and sets "
            "bankMask to eight contiguous banks starting at vaddr[5:1] "
            "base (0xFF shifted by offset class); control request gets "
            "ordinary mask 0x01 and differs from load128 mask."
        ),
        "completion": (
            "All four offset classes plus control compared and settled; "
            "finish ledger accepted=completed=5, outstanding=0. "
            "Unaligned load128 stays out-of-domain."
        ),
    },
    "LP-SC-MASK-PREFETCH": {
        "requirement": "LP-REQ-007",
        "test_nodeid": (
            "tests/test_basic_api.py::"
            "test_mask_prefetch_excludes_bank_read_with_control"
        ),
        "status": "implemented",
        "stimulus": (
            "Paired requests with instrtype=3 (prefetch) and instrtype=0 "
            "on same address/mask, plus an instrtype=3 miss request."
        ),
        "expected": (
            "instrtype=3 excludes bank_read_valid (0) and mtrack S0 valid "
            "(0) while way_en still reflects tag match; non-3 control has "
            "bank_read_valid=1 and mtrack valid; prefetch miss still "
            "emits miss_req with source=3."
        ),
        "completion": (
            "Paired prefetch/non-prefetch and prefetch-miss compared and "
            "settled; finish ledger accepted=completed=3, outstanding=0. "
            "Full prefetch flag/access/latency stays out-of-domain "
            "(OBS-013)."
        ),
    },
    "LP-SC-SPEC-QUERY": {
        "requirement": "LP-REQ-008",
        "test_nodeid": (
            "tests/test_basic_api.py::"
            "test_spec_query_conditions_and_grant_qualified_is_spec_miss"
        ),
        "status": "implemented",
        "stimulus": (
            "Legal candidate with specmiss=1, mshr_full=0, s1_kill=0 and "
            "S2 grant_valid=1; query without grant on a miss; mshr_full=1 "
            "suppression control; specmiss=0 no-query control; hit with "
            "grant; and hit with specmiss=1 query emission."
        ),
        "expected": (
            "Candidate emits one S1 query with vaddr/paddr/grow and S2 "
            "miss_isSpecMiss=1 with miss_id=grant_bits; without grant the "
            "miss stays valid with isSpecMiss=0 and id=grant_bits; mshr_full "
            "and specmiss=0 suppress query; hit with grant or specmiss query "
            "does not set isSpecMiss and remains a hit."
        ),
        "completion": (
            "Query/grant controls compared per request and six UIDs "
            "settled; finish ledger accepted=completed=6, outstanding=0. "
            "candidate/grow/grant-default domains stay gap (OBS-011)."
        ),
    },
}

DEFERRED_SCENARIOS = {
    "LP-SC-KILL-S2": {
        "requirement": "LP-REQ-010",
        "reason": (
            "OBS-008 open: s2_kill valid/cancel representation, handled/"
            "mq_nack/evict/S3 side effects have no independent contract; "
            "no test entry is created and it is outside the pass scope."
        ),
    },
    "LP-SC-RESET": {
        "requirement": "LP-REQ-009",
        "reason": (
            "OBS-009 open: reset edge/polarity/width, in-flight cancel "
            "and post-release defaults/first-transaction window are not "
            "defined; no test entry is created and it is outside the "
            "pass scope."
        ),
    },
}
