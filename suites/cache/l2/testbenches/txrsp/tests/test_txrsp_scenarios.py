"""Native TXRSP leaf scenarios for public-292ba8ef6 / DefaultConfig.

The original four API cases in tests/test_txrsp_api.py retain their node IDs
and inferred pressure checks. Their reserved or unqualified encodings cannot
support functional credit. test_tagged_leaf_transport covers both empty
orders, held append and Q=1 replacement on legal response projections.
Only the independently checked queue invariants use paired observations.
Absolute protocol checks remain scoped to each sender. See the current
refine_tests entry for unproved field mappings and production boundaries.

Implementation should use the registered native env and txrsp_model for
typed Drive/Offer histories, transaction checks and pre/post edge snapshots.
Q is the pending count from the input history. H is the number of constructed
status hits. Control vectors list MSHR ready, blockMSHR, blockSinkB in order.
MainPipe drives io_pipeRsp_valid and io_pipeRsp_bits_* without a ready pin.
MSHR drives io_mshrRsp_valid and its fields, and accepts only at the normal
edge with io_mshrRsp_ready high. RequestArb supplies status group 1 and
MainPipe supplies groups 2 to 4 via io_pipeStatusVec_*.
The leaf consumer drives io_out_ready. Compare all 12 io_out_bits_* fields
when io_out_valid is high. Count a consume only on a normal edge with both
valid and ready high. For a controlled drain, stop both inputs, compare
the next N ready edges for N pending UIDs, then check at least two empty
edges. Check UID order and one delivery per accepted UID from the authored
history before sampling with the existing coverage methods.

Fixed-closure values are inferred diagnostics. Independent field values and
age order come from authored inputs and observed handshakes at the stated
phases. Deferred and out-of-domain scenarios and all six OPEN requirements
keep their dispositions in the specs. The 8800 handoff index supplies
historical context with the original run artifacts still unavailable.
"""

import dataclasses

import pytest

from suites.cache.l2.testbenches.txrsp.env.replay import FIRST_PACKET_CAPTURES, Q14_CAPTURES, load_first_packet, load_q14


@pytest.mark.scenario("SC-TXRSP-PIPE-CAPACITY")
async def test_pipe_capacity_by_block_and_consecutive_edges(txrsp_env, txrsp_model):
    """Check capacity admission through Q=16 and consecutive Pipe writes."""
    offers = tuple(_pipe(f"capacity-{index}", tgt=0x500 + index,
                         txn=0x300 + index) for index in range(16))
    _register(txrsp_env, txrsp_model, offers)
    for offer in offers[:13]:
        await _edge(txrsp_env, txrsp_model, Drive(pipe=offer), pipe_admitted=True)
    status_cases = (
        ((PipeStatus(0, 0, 0, 0),) * 4, (1, 0, 0)),
        ((PipeStatus(1, 2, 2, 0),) + (PipeStatus(0, 0, 0, 0),) * 3,
         (0, 1, 0)),
        ((PipeStatus(1, 2, 2, 0),) * 3 + (PipeStatus(0, 0, 0, 0),),
         (0, 1, 1)),
    )
    for states, vector in status_cases:
        actual = await txrsp_env.probe(Drive(status=states), pressure=True)
        assert (actual.mshr_ready, actual.block_mshr, actual.block_sink_b) == vector
    await txrsp_env.probe(Drive(), pressure=True)
    for offer in offers[13:]:
        _, actual = await _edge(txrsp_env, txrsp_model, Drive(pipe=offer), pipe_admitted=True)
        assert not actual.pre.consumes
    drained = await _finish_drain(txrsp_env, txrsp_model, 16)
    assert tuple(item.completion.uid for item in drained[:16]) == tuple(
        offer.uid for offer in offers)
    assert all(item.completion.fields == OUTPUT_FIELDS for item in drained[:16])


@pytest.mark.scenario("SC-TXRSP-MSHR-WAIT-NEXT")
async def test_mshr_accepts_on_edge_after_capacity_release(txrsp_env, txrsp_model):
    """Hold a real MSHR offer through Q=14 wait, pop and next-edge acceptance."""
    model = txrsp_model
    pipes = tuple(_pipe(f"wait-{index}", tgt=0x480 + index,
                        txn=0x280 + index) for index in range(14))
    waiter = _mshr("waiter", tgt=0x490, txn=0x290)
    _register(txrsp_env, model, (*pipes, waiter))
    for offer in pipes:
        await _edge(txrsp_env, model, Drive(pipe=offer), pipe_admitted=True)

    wait_plan, wait = await _edge(
        txrsp_env, model, Drive(mshr=waiter), expect_mshr=False)
    assert wait_plan.accepted is None and not wait.mshr_accepted
    assert not wait.pre.mshr_ready
    second_wait = await _edge(txrsp_env, model, Drive(mshr=waiter), expect_mshr=False)
    assert not second_wait[1].mshr_accepted and not second_wait[1].pre.mshr_ready

    release_plan, release = await _edge(
        txrsp_env, model, Drive(mshr=waiter, out_ready=True), expect_mshr=False)
    assert release_plan.due.offer.uid == pipes[0].uid
    assert release.completion.uid == pipes[0].uid
    assert not release.pre.mshr_ready and release.post.mshr_ready
    accept_plan, accepted = await _edge(
        txrsp_env, model, Drive(mshr=waiter), expect_mshr=True)
    assert accept_plan.accepted.offer.uid == waiter.uid
    assert accepted.mshr_accepted
    drained = await _finish_drain(txrsp_env, model, 14)
    assert tuple(item.completion.uid for item in drained[:14]) == (
        *(offer.uid for offer in pipes[1:]), waiter.uid)
    assert all(item.completion.fields == OUTPUT_FIELDS for item in drained[:14])


@pytest.mark.scenario("SC-TXRSP-MSHR-WITHDRAW")
async def test_mshr_withdrawal_and_explicit_reoffer(txrsp_env, txrsp_model):
    """Withdraw an unaccepted waiter, then explicitly submit a retry UID."""
    model = txrsp_model
    pipes = tuple(_pipe(f"withdraw-{index}", tgt=0x600 + index,
                        txn=0x400 + index) for index in range(14))
    waiting = _mshr("withdrawn", tgt=0x610, txn=0x410, opcode=0x0E, tag=1)
    _register(txrsp_env, model, (*pipes, waiting))
    for offer in pipes:
        await _edge(txrsp_env, model, Drive(pipe=offer), pipe_admitted=True)
    await _edge(txrsp_env, model, Drive(mshr=waiting), expect_mshr=False)
    release_plan, release = await _edge(
        txrsp_env, model, Drive(mshr=waiting, out_ready=True), expect_mshr=False)
    assert release_plan.due.offer.uid == pipes[0].uid
    assert not release.mshr_accepted and release.post.mshr_ready
    withdrawal_plan, withdrawn = await _edge(
        txrsp_env, model, Drive(), pressure=True, withdraw=waiting.uid)
    assert withdrawal_plan.withdraw == waiting.uid
    assert not withdrawn.pre.mshr_valid and not withdrawn.pre.consumes
    drained = await _finish_drain(txrsp_env, model, 13)
    assert tuple(item.completion.uid for item in drained[:13]) == tuple(
        offer.uid for offer in pipes[1:])

    retry = _mshr("retry", tgt=0x610, txn=0x410, opcode=0x0E, tag=1)
    _register(txrsp_env, model, (retry,))
    accept_plan, accepted = await _edge(txrsp_env, model, Drive(mshr=retry), expect_mshr=True)
    assert accept_plan.accepted.offer == retry and accepted.mshr_accepted
    retried = await _finish_drain(txrsp_env, model, 1)
    assert retried[0].completion.uid == retry.uid
    assert retried[0].pre.out_payload == fixed_closure_response(retry).response


@pytest.mark.scenario("SC-TXRSP-SELECT-LEAF")
async def test_leaf_selection_with_dual_offers_and_pipe_witness(txrsp_env, txrsp_model):
    """Check candidate Pipe selection and later MSHR acceptance on real edges."""
    model = txrsp_model
    pipe = _pipe("select-pipe", tgt=0x650, txn=0x450)
    mshr = _mshr("select-mshr", tgt=0x651, txn=0x451)
    _register(txrsp_env, model, (pipe, mshr))
    both = Drive(pipe=pipe, mshr=mshr)
    plan, actual = await _edge(
        txrsp_env, model, both, pressure=True, pipe_admitted=True, expect_mshr=False)
    assert plan.accepted.offer.uid == pipe.uid and not actual.mshr_accepted
    assert actual.pre.pipe_valid and actual.pre.mshr_valid
    assert actual.post.out_payload == fixed_closure_response(pipe).response

    plan, accepted = await _edge(txrsp_env, model, Drive(mshr=mshr), expect_mshr=True)
    assert plan.accepted.offer.uid == mshr.uid and accepted.mshr_accepted
    drained = await _finish_drain(txrsp_env, model, 2)
    assert tuple(item.completion.uid for item in drained[:2]) == (pipe.uid, mshr.uid)

    full = tuple(_pipe(f"select-full-{index}", tgt=0x680 + index,
                       txn=0x480 + index) for index in range(16))
    _register(txrsp_env, model, full)
    for offer in full:
        await _edge(txrsp_env, model, Drive(pipe=offer), pipe_admitted=True)
    pressure_pipe = _pipe("select-full-pipe", tgt=0x6a0, txn=0x4a0)
    pressure_mshr = _mshr("select-full-mshr", tgt=0x6a1, txn=0x4a1)
    plan, actual = await _edge(
        txrsp_env, model, Drive(pipe=pressure_pipe, mshr=pressure_mshr, out_ready=True),
        pressure=True, pipe_admitted=False, expect_mshr=False)
    assert plan.due.offer.uid == full[0].uid and plan.accepted is None
    assert actual.completion.uid == full[0].uid and not actual.mshr_accepted
    await _edge(txrsp_env, model, Drive(), pressure=True)
    drained = await _finish_drain(txrsp_env, model, 15)
    assert tuple(item.completion.uid for item in drained[:15]) == tuple(
        offer.uid for offer in full[1:])


@pytest.mark.scenario("SC-TXRSP-FLOW-STATUS-12")
async def test_status_groups_1_and_2_select_channel_bit(txrsp_env, txrsp_model):
    """Compare group 1/2 selector vectors while a real Q=13 history is held."""
    offers = tuple(_pipe(f"status12-{index}", tgt=0x300 + index,
                         txn=0x100 + index) for index in range(13))
    _register(txrsp_env, txrsp_model, offers)
    for offer in offers:
        await _edge(txrsp_env, txrsp_model, Drive(pipe=offer), pipe_admitted=True)

    vectors = (
        (0, PipeStatus(1, 2, 0, 0), (0, 1, 0)),
        (0, PipeStatus(1, 0, 2, 0), (1, 0, 0)),
        (0, PipeStatus(1, 0, 2, 1), (0, 1, 0)),
        (0, PipeStatus(1, 2, 0, 1), (1, 0, 0)),
        (0, PipeStatus(0, 2, 0, 0), (1, 0, 0)),
        (1, PipeStatus(1, 2, 0, 0), (0, 1, 0)),
    )
    for slot, status, expected in vectors:
        statuses = [PipeStatus(0, 0, 0, 0) for _ in range(4)]
        statuses[slot] = status
        edge = await txrsp_env.probe(Drive(status=tuple(statuses)), pressure=True)
        assert (edge.mshr_ready, edge.block_mshr, edge.block_sink_b) == expected
    await _finish_drain(txrsp_env, txrsp_model, 13)


@pytest.mark.scenario("SC-TXRSP-FLOW-STATUS-34")
async def test_status_groups_3_and_4_gate_either_hit_path(txrsp_env, txrsp_model):
    """Compare group 3/4 qualifying gates at Q=13 under real native observation."""
    offers = tuple(_pipe(f"status34-{index}", tgt=0x320 + index,
                         txn=0x120 + index) for index in range(13))
    _register(txrsp_env, txrsp_model, offers)
    for offer in offers:
        await _edge(txrsp_env, txrsp_model, Drive(pipe=offer), pipe_admitted=True)

    vectors = (
        (2, PipeStatus(1, 2, 2, 0), (0, 1, 0)),
        (2, PipeStatus(1, 0, 2, 1), (0, 1, 0)),
        (2, PipeStatus(1, 0, 2, 0), (1, 0, 0)),
        (2, PipeStatus(0, 2, 2, 0), (1, 0, 0)),
        (2, PipeStatus(1, 2, 0, 0), (1, 0, 0)),
        (3, PipeStatus(1, 0, 2, 1), (0, 1, 0)),
    )
    for slot, status, expected in vectors:
        statuses = [PipeStatus(0, 0, 0, 0) for _ in range(4)]
        statuses[slot] = status
        edge = await txrsp_env.probe(Drive(status=tuple(statuses)), pressure=True)
        assert (edge.mshr_ready, edge.block_mshr, edge.block_sink_b) == expected
    await _finish_drain(txrsp_env, txrsp_model, 13)


@pytest.mark.scenario("SC-TXRSP-FLOW-COUNT-LEAF")
async def test_four_status_hits_with_three_hit_repeat(txrsp_env, txrsp_model):
    """Compare 0/1/2/3/4/3 qualifying-hit vectors on the native leaf."""
    offers = tuple(_pipe(f"hit-{index}", tgt=0x350 + index,
                         txn=0x150 + index) for index in range(13))
    _register(txrsp_env, txrsp_model, offers)
    for offer in offers:
        await _edge(txrsp_env, txrsp_model, Drive(pipe=offer), pipe_admitted=True)

    active = tuple(PipeStatus(1, 2, 2, 0) for _ in range(4))
    # Four qualifying slots contribute four reservations, including the carry.
    expected = tuple((13 + n < 14, 13 + n >= 14, 13 + n >= 16)
                     for n in (0, 1, 2, 3, 4, 3))
    for count, vector in zip((0, 1, 2, 3, 4, 3), expected, strict=True):
        statuses = tuple(active[index] if index < count else PipeStatus(0, 0, 0, 0)
                         for index in range(4))
        edge = await txrsp_env.probe(Drive(status=statuses), pressure=True)
        assert (edge.mshr_ready, edge.block_mshr, edge.block_sink_b) == vector
    await _finish_drain(txrsp_env, txrsp_model, 13)


@pytest.mark.scenario("SC-TXRSP-FLOW-LIMIT-LEAF")
async def test_flow_controls_at_both_thresholds_and_on_release(txrsp_env, txrsp_model):
    """Check Q=13..16 control vectors and the Q=16 pop release phase."""
    offers = tuple(_pipe(f"limit-{index}", tgt=0x380 + index,
                         txn=0x180 + index) for index in range(16))
    _register(txrsp_env, txrsp_model, offers)
    expected = ((1, 0, 0), (0, 1, 0), (0, 1, 0), (0, 1, 1))
    for count, offer in enumerate(offers, start=1):
        await _edge(txrsp_env, txrsp_model, Drive(pipe=offer), pipe_admitted=True)
        if count in (13, 14, 15, 16):
            edge = await txrsp_env.probe(Drive(), pressure=True)
            assert (edge.mshr_ready, edge.block_mshr, edge.block_sink_b) == expected[count - 13]

    full = await txrsp_env.probe(Drive(), pressure=True)
    assert (full.mshr_ready, full.block_mshr, full.block_sink_b) == (0, 1, 1)
    pop_plan, pop = await _edge(txrsp_env, txrsp_model, Drive(out_ready=True))
    assert pop_plan.due.offer.uid == offers[0].uid
    assert pop.completion.uid == offers[0].uid
    assert (pop.pre.mshr_ready, pop.pre.block_mshr, pop.pre.block_sink_b) == (0, 1, 1)
    assert (pop.post.mshr_ready, pop.post.block_mshr, pop.post.block_sink_b) == (0, 1, 0)
    drained = await _finish_drain(txrsp_env, txrsp_model, 15)
    assert tuple(item.completion.uid for item in drained[:15]) == tuple(
        offer.uid for offer in offers[1:])


@pytest.mark.scenario("SC-TXRSP-PIPE-FIELDS")
async def test_pipe_denied_and_opcode_projection_pairs(txrsp_env, txrsp_model):
    """Compare full response vectors for denied and opcode one-field pairs."""
    model = txrsp_model
    denied_low = _pipe("denied-low", denied=0, tgt=0x401, txn=0x201)
    denied_high = _pipe("denied-high", denied=1, tgt=0x401, txn=0x201)
    low_result = await _single_response(txrsp_env, model, denied_low)
    high_result = await _single_response(txrsp_env, model, denied_high)
    low_fields = low_result.__dict__
    high_fields = high_result.__dict__
    assert {key for key in low_fields if low_fields[key] != high_fields[key]} == {"respErr"}
    assert (low_result.respErr, high_result.respErr) == (0, 3)

    opcode_low = _pipe("opcode-low", tgt=0x402, txn=0x202, opcode=0x13)
    opcode_high = _pipe("opcode-high", tgt=0x402, txn=0x202, opcode=0x53)
    low_opcode_result = await _single_response(txrsp_env, model, opcode_low)
    high_opcode_result = await _single_response(txrsp_env, model, opcode_high, pressure=True)
    assert low_opcode_result == high_opcode_result

    opcode_control = _pipe("opcode-control", tgt=0x402, txn=0x202, opcode=0x12)
    control_result = await _single_response(txrsp_env, model, opcode_control)
    assert low_opcode_result.opcode ^ control_result.opcode == 1
    assert {key for key in low_opcode_result.__dict__
            if low_opcode_result.__dict__[key] != control_result.__dict__[key]} == {"opcode"}


@pytest.mark.scenario("SC-TXRSP-MSHR-FIELDS")
async def test_mshr_fields_after_interleaving_and_pipe_slot_reuse(txrsp_env, txrsp_model):
    """Compare interleaved Pipe/MSHR responses, including reuse after a Pipe."""
    first_pipe = _pipe("pipe-first", denied=1, tgt=0x510, txn=0x310, db=0x765,
                       opcode=0x13, resp=6, fwd=5, pcrd=12, tag=1)
    first_mshr = _mshr("mshr-reuse", tgt=0x611, txn=0x411, opcode=0x0D, tag=1)
    second_pipe = _pipe("pipe-second", denied=0, tgt=0x512, txn=0x312, db=0x767,
                        opcode=0x17, resp=3, fwd=2, pcrd=7, tag=0)
    second_mshr = _mshr("mshr-second", tgt=0x613, txn=0x413, opcode=0x12, tag=0)
    offers = (first_pipe, first_mshr, second_pipe, second_mshr)
    model = txrsp_model
    _register(txrsp_env, model, offers)

    await _edge(txrsp_env, model, Drive(pipe=first_pipe), pipe_admitted=True)
    overlap_plan, overlap = await _edge(
        txrsp_env, model, Drive(mshr=first_mshr, out_ready=True), expect_mshr=True)
    assert overlap_plan.pre_head.offer.uid == first_pipe.uid
    assert overlap.completion.uid == first_pipe.uid
    assert overlap.pre.out_payload == fixed_closure_response(first_pipe).response
    assert overlap.post.out_payload == fixed_closure_response(first_mshr).response

    await _edge(txrsp_env, model, Drive(pipe=second_pipe), pipe_admitted=True)
    await _edge(txrsp_env, model, Drive(mshr=second_mshr), expect_mshr=True)
    observed = await _finish_drain(txrsp_env, model, 3)
    assert tuple(item.completion.uid for item in observed[:3]) == (
        first_mshr.uid, second_pipe.uid, second_mshr.uid)
    assert all(item.completion.fields == OUTPUT_FIELDS for item in observed[:3])
    assert all(item.completion.accepted.expected.response == fixed_closure_response(
        item.completion.accepted.offer).response for item in observed[:3])


@pytest.mark.scenario("SC-TXRSP-PACKING-LEAF")
async def test_packing_srcid_pair_and_visible_bit_control(txrsp_env, txrsp_model):
    """Retain the fixed-closure srcID alias and adjacent visible-bit controls."""
    model = txrsp_model
    src_low = _pipe("src-low", tgt=0x440, txn=0x240, src=0x021)
    src_high = _pipe("src-high", tgt=0x440, txn=0x240, src=0x421)
    low = await _single_response(txrsp_env, model, src_low)
    high = await _single_response(txrsp_env, model, src_high)
    assert low == high
    assert (low.qos, low.cBusy, low.tagOp) == (0, 0, 0)

    visible = _pipe("visible-bit", tgt=0x440, txn=0x241, src=0x021)
    changed = await _single_response(txrsp_env, model, visible)
    assert low.txnID ^ changed.txnID == 1
    assert {key for key in low.__dict__ if low.__dict__[key] != changed.__dict__[key]} == {"txnID"}

    mshr = _mshr("packing-mshr", tgt=0x441, txn=0x242, opcode=0x0C)
    expected = fixed_closure_response(mshr)
    model.expect(mshr, expected)
    txrsp_env.expect(mshr, expected)
    plan, accepted = await _edge(txrsp_env, model, Drive(mshr=mshr), expect_mshr=True)
    assert plan.accepted.offer == mshr and accepted.mshr_accepted
    result = await _finish_drain(txrsp_env, model, 1)
    assert result[0].completion.fields == OUTPUT_FIELDS
    assert result[0].pre.out_payload == expected.response
    assert (expected.response.qos, expected.response.cBusy, expected.response.tagOp) == (0, 0, 0)


def _assert_single_output_bit_change(left, right, mask, *, uid):
    """Compare all twelve fields with an input-selected TxnID bit."""
    assert 0 < mask < 1 << 12 and mask.bit_count() == 1
    a, b = dict(left.items()), dict(right.items())
    assert a.keys() == b.keys() == OUTPUT_FIELDS
    delta = {name: a[name] ^ b[name] for name in a if a[name] != b[name]}
    if delta != {"txnID": mask}:
        raise AssertionError(f"{uid}: expected txnID xor={mask:#05x}, observed {delta}")


def _check_id_pair(left, right, mask, *, uid):
    """Require exact rejection even when the wrong bit has Hamming weight one."""
    _assert_single_output_bit_change(left, right, mask, uid=uid)
    neighbor = mask << 1 if mask in (1, 0x400) else mask >> 1
    misplaced = replace(right, txnID=right.txnID ^ mask ^ neighbor)
    assert (left.txnID ^ misplaced.txnID).bit_count() == 1
    faults = (
        (misplaced, {"txnID": neighbor}),
        (replace(right, txnID=left.txnID), {}),
        (replace(right, resp=right.resp ^ 1), {"txnID": mask, "resp": 1}),
        (replace(right, dbID=right.dbID ^ 1), {"txnID": mask, "dbID": 1}),
    )
    for word, delta in faults:
        with pytest.raises(AssertionError) as caught:
            _assert_single_output_bit_change(left, word, mask, uid=uid)
        assert caught.value.args == (f"{uid}: expected txnID xor={mask:#05x}, observed {delta}",)


def _packing_history(source, identity, uid):
    """Author the snoop TxnID or completed grant DBID before driving the leaf."""
    if source == "snp":
        return _parent_snpresp(uid, requester=0x35, home=0x72, snoop_txn=identity, tagged=True)
    assert source == "ack"
    # Grant DBID becomes CompAck TxnID. The response DBID remains arbitrary.
    offer, expected = _completed_read_ack(
        0x73, identity, grant_seen=True, data_complete=True, tags=(1, 1))
    return replace(offer, uid=uid), expected


async def _consume_parent_leaf_response(txrsp_env, model, offer, expectation):
    """Check an isolated write, next-edge consumption and two quiet edges."""
    assert not txrsp_env.pending and not model.pending
    model.expect(offer, expectation)
    txrsp_env.expect(offer, expectation)
    pipe = isinstance(offer.payload, PipePayload)
    if pipe:
        # Single B status from Slice status.log:47-48. Only the ID varies.
        _, _, single = _slice_snoop_offers()
        drive = Drive(pipe=offer, status=single, out_ready=True)
    else:
        drive = Drive(mshr=offer, out_ready=True)
    plan, write = await _edge(
        txrsp_env, model, drive, pressure=pipe, pipe_admitted=pipe,
        expect_mshr=None if pipe else True,
    )
    pre = write.pre
    assert pre.normal_edge and pre.out_ready and pre.status == drive.status
    assert (pre.pipe_valid, pre.mshr_valid, pre.accepts_mshr) == (pipe, not pipe, not pipe)
    actual = Offer(pre.pipe_uid, pre.pipe_payload) if pipe else Offer(pre.mshr_uid, pre.mshr_payload)
    assert actual == offer == plan.accepted.offer and txrsp_env.pending == (offer.uid,)
    assert not pre.out_valid and write.completion is None
    assert write.post.out_valid and write.post.phase == "post"
    assert expectation.project(write.post.out_payload) == expectation.project(expectation.response)

    _, consume = await _edge(txrsp_env, model, Drive(out_ready=True))
    pop, done = consume.pre, consume.completion
    assert (pop.epoch, pop.cycle) == (pre.epoch, pre.cycle + 1)
    assert pop.consumes and not pop.pipe_valid and not pop.mshr_valid
    assert pop.out_payload == write.post.out_payload and not consume.post.out_valid
    assert expectation.project(pop.out_payload) == expectation.project(expectation.response)
    assert done.uid == offer.uid and done.edge == pop
    assert done.accepted.offer == offer and done.accepted.edge == pre
    assert done.fields == expectation.checked_fields < OUTPUT_FIELDS
    for offset in (2, 3):
        _, quiet = await _edge(txrsp_env, model, Drive(out_ready=True))
        assert (quiet.pre.epoch, quiet.pre.cycle) == (pre.epoch, pre.cycle + offset)
        assert quiet.pre.normal_edge and quiet.pre.out_ready
        assert not quiet.pre.out_valid and not quiet.post.out_valid
        assert not quiet.pre.pipe_valid and not quiet.pre.mshr_valid
        assert quiet.completion is None
    assert not txrsp_env.pending and not model.pending
    return write, done


@pytest.mark.scenario("SC-TXRSP-PACKING-LEAF")
async def test_packing_parent_field_pairs_and_isolated_controls(txrsp_env, txrsp_model, capsys):
    """Check each identity bit in isolation and middle bits across held appends."""
    fields = frozenset({"tgtID", "txnID", "opcode", "respErr", "resp", "traceTag"})
    probe = TxrspCoverage(capture=False)
    initial = {name: g.report()["samples"] for name, g in probe.groups.items()}
    for source, base in (("snp", 0x124), ("ack", 0x340)):
        checked = fields if source == "snp" else fields | {"fwdState", "pCrdType", "tagOp"}
        for bit in (0, 1, 10, 11, *range(2, 10)):
            mask = 1 << bit
            prefix = f"packing-{source}" if mask == 1 else f"packing-{source}-{mask:03x}"
            low = _packing_history(source, base, prefix + "-low")
            high = _packing_history(source, base ^ mask, prefix + "-high")
            assert high[0].payload == replace(low[0].payload, txnID=base ^ mask)
            assert low[0].payload.traceTag == high[0].payload.traceTag == 1
            arms = []
            for (offer, oracle), identity in ((low, base), (high, base ^ mask)):
                assert offer.payload.txnID == oracle.response.txnID == identity
                assert oracle.checked_fields == checked
                arms.append(await _consume_parent_leaf_response(txrsp_env, txrsp_model, offer, oracle))
            (write_a, done_a), (write_b, done_b) = arms
            pop_a, pop_b = done_a.edge, done_b.edge
            assert write_a.pre.status == write_b.pre.status
            assert write_b.pre.cycle == write_a.pre.cycle + 4
            assert write_a.pre.epoch == write_b.pre.epoch
            for a, b in ((write_a.post, write_b.post), (pop_a, pop_b)):
                _check_id_pair(a.out_payload, b.out_payload, mask, uid=f"{prefix}-{a.phase}")
            if source == "ack" and mask == 1:
                _assert_wrong_parent_field(*low, write_a, "fwdState", 1)
            # Retain the fixed-closure diagnostic independently of CHI credit.
            word = pop_a.out_payload
            assert (word.qos, word.cBusy, word.tagOp) == (0, 0, 0)
            if 2 <= bit <= 9:
                controls = ((low, write_a), (high, write_b))
                for direction, ordered in (("ab", controls), ("ba", controls[::-1])):
                    await _held_id_pair(txrsp_env, txrsp_model, ordered, mask, f"{prefix}-{direction}", capsys)
            # Only unmodified completions reach this local eligibility check.
            # No absolute PACKING or source-field checkpoint is asserted here.
            for done in (done_a, done_b):
                delivery = done.coverage_delivery(
                    _cov["Delivery"], sampler_snapshot_type, sampler_status_type,
                    offer_occupancy=0, consume_occupancy=1)
                assert delivery.transport_matched and not delivery.matched
                probe.sample_consumption(delivery)
            assert initial == {name: g.report()["samples"] for name, g in probe.groups.items()}
            with capsys.disabled():
                print(f"TXRSP {prefix} mask={mask:#05x} ids={word.txnID:#05x}/{pop_b.out_payload.txnID:#05x} "
                      f"low={write_a.pre.cycle}/{pop_a.cycle} high={write_b.pre.cycle}/{pop_b.cycle} "
                      f"CHI={len(checked)} relative=12 head+pop quiet=2 faults=neighbor,missing,resp,dbID x2")
    txrsp_env.finish()
    txrsp_model.finish()


@pytest.mark.scenario("SC-TXRSP-INVALID-LEAF")
async def test_invalid_empty_window_after_reset_with_inflight_uid(txrsp_env, txrsp_model):
    """Cancel one queued UID at reset and compare the released empty epoch."""
    model = txrsp_model
    old = _pipe("old-epoch", tgt=0x550, txn=0x650, tag=1)
    _register(txrsp_env, model, (old,))
    await _edge(txrsp_env, model, Drive(pipe=old), pipe_admitted=True)
    held = await txrsp_env.backpressure(cycles=1)
    assert held[0].pre.out_valid and held[0].pre.out_payload == fixed_closure_response(old).response

    cancelled = model.assert_reset(cancel=True)
    reset = await txrsp_env.reset(cancel=True, hold_cycles=1)
    assert tuple(item.offer.uid for item in cancelled) == (old.uid,)
    assert reset.before.out_valid and reset.before.out_payload == fixed_closure_response(old).response
    assert not reset.asserted.out_valid
    assert all(not edge.pre.out_valid and not edge.post.out_valid for edge in reset.held)
    assert not reset.released.out_valid
    model.release_reset()

    empty_low = model.advance(Drive())
    actual_low = await txrsp_env.cycle(empty_low.drive)
    assert not actual_low.pre.out_valid and not actual_low.pre.consumes
    empty_high = model.advance(Drive(out_ready=True))
    actual_high = await txrsp_env.cycle(empty_high.drive)
    assert not actual_high.pre.out_valid and not actual_high.pre.consumes

    new = _pipe("new-epoch", tgt=0x551, txn=0x651, opcode=0x16, tag=0)
    _register(txrsp_env, model, (new,))
    plan, actual = await _edge(txrsp_env, model, Drive(pipe=new, out_ready=True), pipe_admitted=True)
    assert plan.pre_head is None and plan.post_head.offer.uid == new.uid
    assert actual.completion is None
    drained = await _finish_drain(txrsp_env, model, 1)
    assert drained[0].completion.uid == new.uid
    assert drained[0].pre.out_payload == fixed_closure_response(new).response


@pytest.mark.scenario("SC-TXRSP-INVALID-LEAF")
async def test_invalid_empty_window_after_settled_silent_reset(txrsp_env, txrsp_model, capsys):
    """Check post-reset invalid-ready edges after every accepted UID is settled."""
    model = txrsp_model
    # Settle a legal tagged no-data response, never the reserved _pipe default.
    settled, expected = _parent_snpresp(
        "settled-before-reset", requester=0x35, home=0x72, snoop_txn=0x500,
    )
    _register_parent_history(txrsp_env, model, ((settled, expected),))
    plan, accepted = await _edge(
        txrsp_env, model, Drive(pipe=settled), pipe_admitted=True)
    assert plan.accepted.offer.uid == settled.uid
    assert accepted.pre.pipe_valid and not accepted.pre.mshr_valid

    drained = await _finish_drain(txrsp_env, model, 1)
    completion = drained[0].completion
    assert completion.uid == settled.uid
    assert completion.fields == expected.checked_fields
    assert completion.edge.out_payload.opcode == 0x01
    # Retain the separate inferred fixed-closure check on both valid samples.
    # No all-field receipt or reset recovery credit follows from this equality.
    candidate = fixed_closure_response(settled).response
    assert accepted.post.out_payload == candidate
    assert completion.edge.out_payload == candidate
    assert all(item.completion is None for item in drained[1:])
    assert all(not item.pre.out_valid and not item.post.out_valid for item in drained[1:])

    assert accepted.pre.pipe_uid == settled.uid and not accepted.pre.out_valid
    assert accepted.completion is None and not accepted.pre.consumes
    assert completion.edge.consumes and completion.edge.cycle == accepted.pre.cycle + 1
    assert all(item.pre.out_ready and not item.pre.pipe_valid and not item.pre.mshr_valid
               and item.pre.epoch == model.epoch for item in drained)
    assert not txrsp_env.pending and not model.pending
    cancelled = model.assert_reset()
    assert cancelled == ()
    reset = await txrsp_env.reset(hold_cycles=1)
    model.release_reset()
    assert reset.before.native_tick == drained[-1].post.native_tick
    assert reset.before.cycle == drained[-1].post.cycle

    sampler = TxrspCoverage()
    _check_empty_reset(txrsp_env, model, reset, completion.edge.epoch, sampler, capsys,
                       history="drained")
    compared = frozenset({"CP-TXRSP-INVALID"})
    epoch = reset.released.epoch
    assert epoch == completion.edge.epoch + 1
    invalid_edges = []
    for ready in (False, True):
        plan = model.advance(Drive(out_ready=ready))
        actual = await txrsp_env.cycle(plan.drive)
        edge = actual.pre
        assert edge.epoch == epoch and edge.phase == "pre" and not edge.reset
        assert edge.out_ready is ready
        assert not edge.pipe_valid and not edge.mshr_valid
        assert not edge.out_valid and not edge.accepts_mshr and not edge.consumes
        assert actual.completion is None
        assert not actual.post.out_valid
        invalid_edges.append(edge)
        sampler.sample_edge(
            edge.coverage_snapshot(sampler_snapshot_type, sampler_status_type, occupancy=0),
            compared=compared,
            empty_history="reset",
        )

    with capsys.disabled():
        print(
            "TXRSP silent reset settled ledger: "
            f"uid={settled.uid} opcode={completion.edge.out_payload.opcode:#x} "
            f"accepted_cycle={accepted.pre.cycle} "
            f"accepted_tick={accepted.pre.native_tick} consume_cycle={completion.edge.cycle} "
            f"consume_tick={completion.edge.native_tick} epoch={completion.edge.epoch} "
            f"checked_fields={sorted(completion.fields)}"
        )
        print(
            f"TXRSP silent reset release: epoch={reset.released.epoch} "
            f"native_tick={reset.released.native_tick}"
        )
        for edge in invalid_edges:
            print(
                f"TXRSP silent reset empty edge: cycle={edge.cycle} "
                f"native_tick={edge.native_tick} epoch={edge.epoch} "
                f"ready={int(edge.out_ready)} valid={int(edge.out_valid)} "
                f"pipe_valid={int(edge.pipe_valid)} mshr_valid={int(edge.mshr_valid)} "
                f"mshr_ready={int(edge.mshr_ready)} consume={int(edge.consumes)}"
            )

    # Check the new identity independently within the six-field contract.
    # Keep the inferred whole-word diagnostic separate from RESET.new_epoch.
    fresh, oracle = _parent_snpresp(
        "settled-after-reset", requester=0x36, home=0x72, snoop_txn=0x501)
    assert fresh.uid != settled.uid and fresh.wire_identity != settled.wire_identity
    _register_parent_history(txrsp_env, model, ((fresh, oracle),))
    plan, write = await _edge(txrsp_env, model, Drive(pipe=fresh, out_ready=True),
                              pipe_admitted=True)
    assert plan.accepted.offer == fresh and plan.accepted.epoch == epoch
    assert write.pre.epoch == write.post.epoch == epoch
    assert write.pre.pipe_uid == fresh.uid and write.pre.cycle == invalid_edges[-1].cycle + 1
    assert not write.pre.out_valid and not write.pre.consumes and write.completion is None
    assert write.post.out_valid and write.post.out_payload == fixed_closure_response(fresh).response
    pop, *tail = await _finish_drain(txrsp_env, model, 1)
    assert pop.pre.consumes and pop.pre.cycle == write.post.cycle + 1
    assert pop.completion.uid == fresh.uid and pop.completion.fields == oracle.checked_fields
    assert pop.pre.out_payload == write.post.out_payload and not pop.post.out_valid
    assert all(item.pre.epoch == item.post.epoch == epoch and item.pre.out_ready
               and not item.pre.out_valid and not item.post.out_valid for item in tail)
    with capsys.disabled():
        print(f"TXRSP drained recovery uid={fresh.uid} identity={fresh.wire_identity} "
              f"epoch={epoch} write={write.pre.cycle} pop={pop.pre.cycle} "
              f"fields={sorted(pop.completion.fields)} quiet_tail={len(tail)}")


@pytest.mark.scenario("SC-TXRSP-FULL-HISTORY")
async def test_full_refuses_pipe_before_and_during_pop(txrsp_env, txrsp_model, capsys):
    """Reject full pressure offers both stalled and alongside the old pop."""
    model = txrsp_model
    initial = tuple(_pipe(f"full-{index}", tgt=0x700 + index,
                          txn=0x500 + index, tag=index & 1) for index in range(16))
    rejected_stall = _pipe("rejected-stall", tgt=0x740, txn=0x540)
    rejected_pop = _pipe("rejected-pop", tgt=0x741, txn=0x541)
    after_pop = _pipe("after-pop", tgt=0x742, txn=0x542, opcode=0x1a)
    _register(txrsp_env, model, (*initial, after_pop))
    for offer in initial:
        await _edge(txrsp_env, model, Drive(pipe=offer), pipe_admitted=True)

    plan, actual = await _edge(
        txrsp_env, model, Drive(pipe=rejected_stall), pressure=True, pipe_admitted=False)
    assert plan.pre_head.offer.uid == initial[0].uid
    _check_full_stall(plan, actual, rejected_stall, txrsp_env, model, initial, capsys)
    plan, actual = await _edge(
        txrsp_env, model, Drive(pipe=rejected_pop, out_ready=True),
        pressure=True, pipe_admitted=False)
    assert plan.due.offer.uid == initial[0].uid and plan.accepted is None
    assert actual.completion.uid == initial[0].uid
    plan, actual = await _edge(
        txrsp_env, model, Drive(pipe=after_pop), pipe_admitted=True)
    assert plan.accepted.offer.uid == after_pop.uid
    drained = await _finish_drain(txrsp_env, model, 16)
    expected = tuple(offer.uid for offer in initial[1:]) + (after_pop.uid,)
    assert tuple(item.completion.uid for item in drained[:16]) == expected
    assert all(item.completion.fields == OUTPUT_FIELDS for item in drained[:16])


@pytest.mark.scenario("SC-TXRSP-CONCURRENT-OLD-NEW")
async def test_pipe_append_during_old_head_pop_at_q1_and_q15(txrsp_env, txrsp_model):
    """Check real Pipe write/read overlap at Q=1 and Q=15."""
    model = txrsp_model
    q1_old = _pipe("q1-old", tgt=0x101, txn=0x201, tag=0)
    q1_new = _pipe("q1-new", tgt=0x102, txn=0x202, opcode=0x15, tag=1)
    q15 = tuple(_pipe(f"q15-{index}", tgt=0x200 + index,
                      txn=0x300 + index, tag=index & 1) for index in range(15))
    q15_new = _pipe("q15-new", tgt=0x2ff, txn=0x3ff, opcode=0x19, tag=1)
    _register(txrsp_env, model, (q1_old, q1_new))

    await _edge(txrsp_env, model, Drive(pipe=q1_old), pipe_admitted=True)
    plan, overlap = await _edge(
        txrsp_env, model, Drive(pipe=q1_new, out_ready=True), pipe_admitted=True)
    assert plan.pre_head.offer.uid == q1_old.uid
    assert plan.due.offer.uid == q1_old.uid
    assert plan.post_head.offer.uid == q1_new.uid
    assert overlap.completion.uid == q1_old.uid
    drained = await _finish_drain(txrsp_env, model, 1)
    assert drained[0].completion.uid == q1_new.uid

    _register(txrsp_env, model, (*q15, q15_new))
    for offer in q15:
        await _edge(txrsp_env, model, Drive(pipe=offer), pipe_admitted=True)
    plan, overlap = await _edge(
        txrsp_env, model, Drive(pipe=q15_new, out_ready=True), pipe_admitted=True)
    assert plan.pre_head.offer.uid == q15[0].uid
    assert plan.post_head.offer.uid == q15[1].uid
    assert overlap.completion.uid == q15[0].uid
    drained = await _finish_drain(txrsp_env, model, 15)
    assert tuple(item.completion.uid for item in drained[:15]) == (
        *(offer.uid for offer in q15[1:]), q15_new.uid)
    assert all(item.completion.fields == OUTPUT_FIELDS for item in drained[:15])


@pytest.mark.scenario("SC-TXRSP-WRAP-AGE")
async def test_fifo_age_across_separate_read_and_write_wraps(txrsp_env, txrsp_model):
    """Cross both ring boundaries with admitted writes and observed reads."""
    offers = tuple(_pipe(f"wrap-{index}", tgt=0x100 + index,
                         txn=0x700 + index) for index in range(50))
    _register(txrsp_env, txrsp_model, offers)
    for offer in offers[:15]:
        await _edge(txrsp_env, txrsp_model, Drive(pipe=offer), pipe_admitted=True)

    consumed = []
    for offer in offers[15:]:
        plan, actual = await _edge(
            txrsp_env, txrsp_model, Drive(pipe=offer, out_ready=True), pipe_admitted=True)
        assert plan.due is not None
        assert actual.completion.uid == plan.due.offer.uid
        assert actual.completion.fields == OUTPUT_FIELDS
        consumed.append(actual.completion.uid)
    drained = await _finish_drain(txrsp_env, txrsp_model, 15)
    consumed.extend(item.completion.uid for item in drained[:15])
    assert tuple(consumed) == tuple(offer.uid for offer in offers)
    assert all(item.completion is None for item in drained[15:])


def _async_diagnostic_vector():
    # Preserve the original reserved leaf vector in both arms of the diagnostic.
    old = _pipe("async-old", tgt=0x520, txn=0x320, tag=1)
    return old, fixed_closure_response(old)


async def _present_old_head(txrsp_env, model, old, expected):
    """Common prefix through the stable instant before either branch."""
    _register_parent_history(txrsp_env, model, ((old, expected),))
    plan, write = await _edge(txrsp_env, model, Drive(pipe=old), pipe_admitted=True)
    assert plan.pre_head is None and plan.accepted.offer == old
    assert write.pre.pipe_valid and write.pre.pipe_uid == old.uid
    assert not write.pre.out_valid and not write.pre.consumes and write.completion is None
    before = await txrsp_env.probe(Drive(), pressure=True)
    assert before.phase == "between" and not before.reset
    assert before.native_tick == write.post.native_tick > write.pre.native_tick
    assert before.cycle == write.post.cycle and before.epoch == write.pre.epoch == model.epoch
    assert not before.pipe_valid and not before.mshr_valid and not before.out_ready
    assert before.out_valid and before.out_payload == write.post.out_payload
    assert expected.project(before.out_payload) == expected.project(expected.response)
    assert txrsp_env.pending == (old.uid,) and model.pending == (plan.accepted,)
    return before


@pytest.mark.scenario("SC-TXRSP-RESET-ASYNC-EPOCH")
async def test_async_clear_before_clock_and_new_epoch_delivery(txrsp_env, txrsp_model, capsys):
    """Fixed-closure diagnostic for the original reserved leaf vector."""
    model = txrsp_model
    old, expected = _async_diagnostic_vector()
    before = await _present_old_head(txrsp_env, model, old, expected)
    assert before.out_payload == fixed_closure_response(old).response

    cancelled = model.assert_reset(cancel=True)
    asserted = await txrsp_env.set_reset(True, cancel=True)
    assert tuple(item.offer.uid for item in cancelled) == (old.uid,)
    assert asserted.native_tick == before.native_tick
    assert not asserted.out_valid
    held = await txrsp_env.cycle(Drive(reset=True))
    assert not held.pre.out_valid and not held.post.out_valid
    released = await txrsp_env.set_reset(False)
    model.release_reset()
    assert not released.out_valid
    assert asserted.reset and held.pre.reset and held.post.reset and not released.reset
    assert before.epoch + 1 == asserted.epoch == held.pre.epoch == held.post.epoch
    assert released.epoch == model.epoch == asserted.epoch
    assert before.native_tick == held.pre.native_tick < held.post.native_tick
    assert released.native_tick == held.post.native_tick
    assert held.completion is None
    for edge in (asserted, held.pre, held.post, released):
        assert not edge.pipe_valid and not edge.mshr_valid and not edge.out_ready
        assert not edge.accepts_mshr and not edge.consumes
    with capsys.disabled():
        print(f"TXRSP diagnostic reset uid={old.uid} before={before.out_payload} "
              f"ticks={before.native_tick}->{released.native_tick} "
              f"epoch={before.epoch}->{released.epoch} asserted_valid={asserted.out_valid} "
              f"released_valid={released.out_valid}")

    empty = model.advance(Drive())
    actual_empty = await txrsp_env.cycle(empty.drive)
    assert not actual_empty.pre.out_valid and not actual_empty.pre.consumes
    new = _pipe("async-new", tgt=0x521, txn=0x321, opcode=0x1c)
    _register(txrsp_env, model, (new,))
    await _edge(txrsp_env, model, Drive(pipe=new), pipe_admitted=True)
    drained = await _finish_drain(txrsp_env, model, 1)
    assert drained[0].completion.uid == new.uid
    assert drained[0].pre.out_payload == fixed_closure_response(new).response


@pytest.mark.scenario("SC-TXRSP-RESET-ASYNC-EPOCH")
@pytest.mark.parametrize("history", ["leaf-diagnostic", "tagged-snpresp"])
async def test_old_head_without_reset(txrsp_env, txrsp_model, capsys, history):
    """Match the async diagnostic exactly, then check a distinct legal history."""
    model = txrsp_model
    if history == "leaf-diagnostic":
        old, expected = _async_diagnostic_vector()
    else:
        old, expected = _parent_snpresp(
            "tagged-old", requester=0x35, home=0x72, snoop_txn=0x500)
    before = await _present_old_head(txrsp_env, model, old, expected)
    unchanged = await txrsp_env.probe(Drive())
    _, held = await _edge(txrsp_env, model)
    released = await txrsp_env.probe(Drive())
    _, quiet = await _edge(txrsp_env, model)
    assert unchanged == before
    assert before.native_tick == held.pre.native_tick < held.post.native_tick
    assert held.post.native_tick == released.native_tick == quiet.pre.native_tick
    assert quiet.post.native_tick > quiet.pre.native_tick
    assert held.pre.cycle == held.post.cycle == released.cycle == before.cycle + 1
    assert quiet.pre.cycle == quiet.post.cycle == released.cycle + 1
    for edge in (unchanged, held.pre, held.post, released, quiet.pre, quiet.post):
        assert not edge.reset and edge.epoch == before.epoch == model.epoch
        assert not edge.pipe_valid and not edge.mshr_valid and not edge.out_ready
        assert not edge.accepts_mshr and not edge.consumes
        assert edge.out_valid and edge.out_payload == before.out_payload
    assert held.completion is None and quiet.completion is None
    assert txrsp_env.pending == (old.uid,) == tuple(item.offer.uid for item in model.pending)
    pop, *tail = await _finish_drain(txrsp_env, model, 1)
    assert pop.pre.native_tick == quiet.post.native_tick
    assert pop.pre.consumes and pop.pre.out_payload == before.out_payload
    assert pop.completion.uid == old.uid and pop.completion.fields == expected.checked_fields
    assert not pop.post.out_valid
    for item in (pop, *tail):
        assert item.pre.out_ready and item.post.native_tick > item.pre.native_tick
        for edge in (item.pre, item.post):
            assert not edge.reset and edge.epoch == before.epoch
            assert not edge.pipe_valid and not edge.mshr_valid
    assert all(not item.pre.out_valid and not item.post.out_valid for item in tail)
    with capsys.disabled():
        print(f"TXRSP no reset {history} uid={old.uid} before={before.out_payload} "
              f"ticks={before.native_tick}->{released.native_tick} epoch={before.epoch} "
              f"released_valid={released.out_valid} pop={pop.completion.uid} "
              f"pop_tick={pop.pre.native_tick} quiet_tail={len(tail)}")


@pytest.mark.scenario("SC-TXRSP-RESET-ASYNC-EPOCH")
async def test_settled_empty_reset_logical_phases(txrsp_env, txrsp_model, capsys):
    """Compare real async, held-edge and released snapshots from an empty queue."""
    model = txrsp_model
    txrsp_env.finish()
    model.finish()
    assert not txrsp_env.pending and not model.pending

    model_before_epoch = model.epoch
    model.assert_reset(cancel=True)
    reset = await txrsp_env.reset(cancel=True, hold_cycles=1)
    model.release_reset()
    _check_empty_reset(txrsp_env, model, reset, model_before_epoch, TxrspCoverage(), capsys,
                       history="startup")


def _check_empty_reset(txrsp_env, model, reset, model_before_epoch, sampler, capsys, *, history):
    """Compare all monitor observations before crediting the three empty phases."""
    assert len(reset.held) == 1
    before = reset.before
    asserted = reset.asserted
    held = reset.held[0]
    released = reset.released
    assert before.phase == "before" and not before.reset
    assert before.native_tick == asserted.native_tick
    assert asserted.phase == "asserted" and asserted.reset
    assert asserted.epoch == before.epoch + 1 == model_before_epoch + 1
    assert held.pre.phase == "pre" and held.post.phase == "post"
    assert held.pre.reset and held.post.reset
    assert held.pre.native_tick < held.post.native_tick
    assert held.post.cycle > before.cycle
    assert released.phase == "released" and not released.reset
    assert released.native_tick == held.post.native_tick
    assert released.cycle == held.post.cycle
    assert released.epoch == asserted.epoch

    observations = (before, asserted, held.pre, held.post, released)
    for observation in observations:
        assert not observation.pipe_valid and not observation.mshr_valid
        assert not observation.out_valid and not observation.out_ready
        assert not observation.consumes
        assert not observation.accepts_mshr
    assert held.completion is None
    assert before.cycle == asserted.cycle == held.pre.cycle - 1
    assert held.pre.cycle == held.post.cycle and released.epoch == model.epoch
    assert not txrsp_env.pending and not model.pending

    compared = frozenset({"CP-TXRSP-RESET-LOGICAL"})
    before_snapshot = before.coverage_snapshot(
        sampler_snapshot_type, sampler_status_type, occupancy=0,
    )
    held_snapshot = held.post.coverage_snapshot(
        sampler_snapshot_type, sampler_status_type, occupancy=0,
    )
    assert asserted.native_tick == held.pre.native_tick < held.post.native_tick
    assert held_snapshot.reset and held_snapshot.sources == "none"
    assert held_snapshot.occupancy == len(model.pending) == len(txrsp_env.pending) == 0
    assert not held_snapshot.out_valid
    assert not held.post.accepts_mshr and not held.post.consumes
    assert held.pre.epoch == held_snapshot.epoch == asserted.epoch == released.epoch
    with capsys.disabled():
        print(
            "TXRSP held.post adapter input "
            f"phase={held_snapshot.phase} tick={held.pre.native_tick}->{held.post.native_tick} "
            f"reset={int(held_snapshot.reset)} sources={held_snapshot.sources} "
            f"pipe_valid={int(held_snapshot.pipe_valid)} mshr_valid={int(held_snapshot.mshr_valid)} "
            f"occupancy={held_snapshot.occupancy} out_valid={int(held_snapshot.out_valid)} "
            f"accept={int(held.post.accepts_mshr)} consume={int(held.post.consumes)} "
            f"epoch={held_snapshot.epoch} asserted_epoch={asserted.epoch}"
        )

    # The monitor labels the checked held-edge sample by its edge phase.
    phase_snapshots = (
        asserted.coverage_snapshot(sampler_snapshot_type, sampler_status_type, occupancy=0),
        dataclasses.replace(held_snapshot, phase="held"),
        released.coverage_snapshot(sampler_snapshot_type, sampler_status_type, occupancy=0),
    )
    for observation in phase_snapshots:
        sampler.sample_reset_phase(before_snapshot, observation, compared=compared)

    report = sampler.groups["G-TXRSP-RESET"].report()
    counts = report["points"][0]["counts"]
    assert counts["empty/async"] == 1
    assert counts["empty/held"] == 1
    assert counts["empty/released"] == 1
    with capsys.disabled():
        print(
            f"TXRSP empty reset history={history} cycles={before.cycle}->{released.cycle} "
            f"epoch={before.epoch}->{asserted.epoch}, "
            f"assert_tick={asserted.native_tick}, held_ticks="
            f"{held.pre.native_tick}->{held.post.native_tick}, "
            f"release_tick={released.native_tick}, bins={counts}"
        )


@pytest.mark.scenario("SC-TXRSP-RESET-RAM-VISIBLE")
async def test_reset_held_pipe_attempt_has_no_valid_delivery(txrsp_env, txrsp_model):
    """Observe reset-held idle and Pipe-attempt paths at the output pins."""
    model = txrsp_model
    old = _pipe("ram-old", tgt=0x530, txn=0x330, tag=1)
    attempt = _pipe("ram-attempt", tgt=0x531, txn=0x331, tag=0)
    _register(txrsp_env, model, (old,))
    await _edge(txrsp_env, model, Drive(pipe=old), pipe_admitted=True)
    before = await txrsp_env.probe(Drive(), pressure=True)
    assert before.out_valid and before.out_payload == fixed_closure_response(old).response
    model.assert_reset(cancel=True)
    asserted = await txrsp_env.set_reset(True, cancel=True)
    assert asserted.out_valid is False
    idle_held = await txrsp_env.cycle(Drive(reset=True))
    assert not idle_held.pre.out_valid and not idle_held.post.out_valid

    _, attempted = await _edge(
        txrsp_env, model, Drive(pipe=attempt, reset=True), pressure=True,
        pipe_admitted=False)
    assert not attempted.pre.out_valid and not attempted.post.out_valid
    released = await txrsp_env.set_reset(False)
    model.release_reset()
    assert not released.out_valid

    fresh = _pipe("ram-new", tgt=0x532, txn=0x332, opcode=0x1d)
    _register(txrsp_env, model, (fresh,))
    await _edge(txrsp_env, model, Drive(pipe=fresh), pipe_admitted=True)
    drained = await _finish_drain(txrsp_env, model, 1)
    assert drained[0].completion.uid == fresh.uid
    assert drained[0].pre.out_payload == fixed_closure_response(fresh).response
    assert all(item.completion.uid != attempt.uid for item in drained[:1])


@pytest.mark.scenario("SC-TXRSP-RESET-FLOW-COMB")
async def test_reset_control_vectors_without_clock_edge(txrsp_env, txrsp_model):
    """Compare full, asserted-reset and released combinational controls."""
    model = txrsp_model
    full = tuple(_pipe(f"flow-reset-{index}", tgt=0x580 + index,
                       txn=0x380 + index) for index in range(16))
    _register(txrsp_env, model, full)
    for offer in full:
        await _edge(txrsp_env, model, Drive(pipe=offer), pipe_admitted=True)
    before = await txrsp_env.probe(Drive(), pressure=True)
    assert (before.mshr_ready, before.block_mshr, before.block_sink_b) == (0, 1, 1)

    model.assert_reset(cancel=True)
    asserted = await txrsp_env.set_reset(True, cancel=True)
    assert asserted.out_valid is False
    assert (asserted.block_mshr, asserted.block_sink_b) == (0, 0)
    held = await txrsp_env.cycle(Drive(reset=True))
    assert not held.pre.out_valid and not held.post.out_valid
    no_offer = await txrsp_env.probe(Drive(reset=True), pressure=True)
    assert (no_offer.mshr_ready, no_offer.block_mshr, no_offer.block_sink_b) == (1, 0, 0)
    attempt = _pipe("flow-reset-attempt", tgt=0x5a0, txn=0x3a0)
    during = await txrsp_env.probe(Drive(pipe=attempt, reset=True), pressure=True)
    assert (during.mshr_ready, during.block_mshr, during.block_sink_b) == (0, 0, 0)
    idle_status = (PipeStatus(1, 2, 2, 0),) * 4
    status_during = await txrsp_env.probe(
        Drive(status=idle_status, reset=True), pressure=True)
    assert (status_during.block_mshr, status_during.block_sink_b) == (0, 0)

    released = await txrsp_env.set_reset(False)
    model.release_reset()
    assert not released.out_valid
    normal = await txrsp_env.probe(Drive(), pressure=True)
    assert (normal.mshr_ready, normal.block_mshr, normal.block_sink_b) == (1, 0, 0)

    fresh = _pipe("flow-reset-new", tgt=0x5a1, txn=0x3a1, opcode=0x1e)
    _register(txrsp_env, model, (fresh,))
    await _edge(txrsp_env, model, Drive(pipe=fresh), pipe_admitted=True)
    drained = await _finish_drain(txrsp_env, model, 1)
    assert drained[0].completion.uid == fresh.uid
    assert drained[0].pre.out_payload == fixed_closure_response(fresh).response


# Native transaction helpers shared by the scenario checks below.
from dataclasses import replace

from suites.cache.l2.testbenches.txrsp.checker import PairedFifo, TxrspChecker
from suites.cache.l2.testbenches.txrsp.model import fixed_closure_response
from suites.cache.l2.testbenches.txrsp.transactions import Drive, ExpectedResponse, MshrPayload, Offer, PipePayload, PipeStatus, Response


def _pipe(uid, *, denied=0, tgt=0x100, src=0x055, txn=0x200, db=0x321,
          opcode=0x13, resp=5, fwd=3, pcrd=9, tag=1):
    return Offer(uid, PipePayload(denied, tgt + uid if isinstance(uid, int) else tgt,
                                  src, txn + uid if isinstance(uid, int) else txn,
                                  db, opcode, resp, fwd, pcrd, tag))


def _mshr(uid, *, tgt=0x300, txn=0x400, opcode=0x0B, tag=0):
    return Offer(uid, MshrPayload(tgt + uid if isinstance(uid, int) else tgt,
                                  txn + uid if isinstance(uid, int) else txn,
                                  opcode, tag))


def _register(txrsp_env, model, offers):
    for offer in offers:
        expected = fixed_closure_response(offer)
        model.expect(offer, expected)
        txrsp_env.expect(offer, expected)


async def _edge(txrsp_env, model, drive=Drive(), *, pressure=False, pipe_admitted=None,
                expect_mshr=None, withdraw=None):
    plan = model.advance(drive, pressure=pressure, pipe_admitted=pipe_admitted,
                         expect_mshr=expect_mshr, withdraw=withdraw)
    actual = await txrsp_env.cycle(drive, pressure=pressure,
                             pipe_admitted=plan.pipe_admitted,
                             expect_mshr=plan.expect_mshr, withdraw=withdraw)
    assert actual.pre.consumes == (plan.due is not None)
    assert actual.mshr_accepted == (plan.expect_mshr is True)
    assert actual.pre.out_valid == (plan.pre_head is not None)
    if plan.pre_head is not None:
        expected = plan.pre_head.expectation
        assert expected.project(actual.pre.out_payload) == expected.project(expected.response)
    assert actual.post.out_valid == (plan.post_head is not None)
    if plan.post_head is not None:
        expected = plan.post_head.expectation
        assert expected.project(actual.post.out_payload) == expected.project(expected.response)
    return plan, actual


async def _finish_drain(txrsp_env, model, count, *, sampler=None, compared=frozenset(),
                        deliveries=None):
    planned = model.drain(timeout_cycles=max(1, count), observe_cycles=2)
    observed = await txrsp_env.drain(timeout_cycles=max(1, count), observe_cycles=2)
    assert len(planned) == len(observed) == count + 2
    assert all(item.completion is not None for item in observed[:count])
    assert all(item.completion is None for item in observed[count:])
    txrsp_env.finish()
    model.finish()
    if sampler is not None:
        accepted = []
        occupancy = count
        for item in observed:
            snapshot = item.pre.coverage_snapshot(
                sampler_snapshot_type, sampler_status_type, occupancy=occupancy)
            sampler.sample_edge(snapshot, compared=compared,
                                fields=OUTPUT_FIELDS if snapshot.out_valid else frozenset())
            if item.completion is not None:
                accepted.append(item.completion.uid)
                occupancy -= 1
        if deliveries is not None:
            sampler.sample_drain(tuple(deliveries), deliveries,
                                 [observed[-2].pre.coverage_snapshot(
                                      sampler_snapshot_type, sampler_status_type, occupancy=0),
                                  observed[-1].pre.coverage_snapshot(
                                      sampler_snapshot_type, sampler_status_type, occupancy=0)],
                                 compared=compared)
        assert occupancy == 0
    return observed


# Load the coverage adapters without colliding with the installed coverage package.
from pathlib import Path as _Path
from runpy import run_path as _run_path
_cov = _run_path(str(_Path(__file__).resolve().parents[1] / "coverage.py"))
TxrspCoverage = _cov["TxrspCoverage"]
OUTPUT_FIELDS = _cov["OUTPUT_FIELDS"]
sampler_snapshot_type = _cov["Snapshot"]
sampler_status_type = _cov["Status"]


async def _single_response(txrsp_env, model, offer, *, pressure=False):
    expected = fixed_closure_response(offer)
    model.expect(offer, expected)
    txrsp_env.expect(offer, expected)
    _, write = await _edge(
        txrsp_env, model, Drive(pipe=offer, out_ready=True),
        pressure=pressure, pipe_admitted=True)
    assert not write.pre.out_valid and write.post.out_valid
    _, consume = await _edge(txrsp_env, model, Drive(out_ready=True))
    assert consume.completion.uid == offer.uid
    assert consume.completion.fields == OUTPUT_FIELDS
    assert consume.pre.out_payload == expected.response
    await _edge(txrsp_env, model, Drive(out_ready=True))
    await _edge(txrsp_env, model, Drive(out_ready=True))
    txrsp_env.finish()
    model.finish()
    return consume.pre.out_payload


_PIPE_ADMISSION = frozenset({"CP-TXRSP-PIPE-ADMIT"})
_MSHR_HANDSHAKE = frozenset({"CP-TXRSP-MSHR-HANDSHAKE"})
_RSP_IDENTITY = frozenset({"tgtID", "txnID", "opcode"})


def _parent_snpresp(uid, *, requester, home, snoop_txn, tagged=True):
    """MainPipe response for a legal no-data, non-forwarded invalid-line snoop."""
    trace_tag = int(tagged)
    offer = Offer(uid, PipePayload(
        denied=0, tgtID=requester, srcID=home, txnID=snoop_txn, dbID=0,
        chiOpcode=0x01, resp=0, fwdState=0, pCrdType=0, traceTag=trace_tag,
    ))
    checked_fields = _RSP_IDENTITY | {"resp", "respErr"}
    if tagged:
        checked_fields |= {"traceTag"}
    expectation = ExpectedResponse(
        Response(qos=0, tgtID=requester, txnID=snoop_txn, opcode=0x01, respErr=0,
                 resp=0, fwdState=0, cBusy=0, dbID=0, pCrdType=0, tagOp=0,
                 traceTag=trace_tag),
        "IHI 0050E.b §13.10.17 Table 13-14 RSP, §9.4.7 Tables 9-14/9-15, "
        "Table A-8 and §11.5.1: SnpResp identity, Resp=I, RespErr=OK, "
        "and TraceTag=1 for a tagged snoop",
        checked_fields=checked_fields,
    )
    return offer, expectation


def _parent_compack(uid, *, home, grant_dbid, associated_tags_set):
    """MSHR CompAck after its grant/data history has completed."""
    trace_tag = int(associated_tags_set)
    offer = Offer(uid, MshrPayload(
        tgtID=home, txnID=grant_dbid, opcode=0x02, traceTag=trace_tag,
    ))
    # Table A-8's CompAck Resp=0a is carried on the shared Resp/FwdState wire.
    checked_fields = _RSP_IDENTITY | {"respErr", "resp", "fwdState", "pCrdType", "tagOp"}
    if associated_tags_set:
        checked_fields |= {"traceTag"}
    expectation = ExpectedResponse(
        Response(qos=0, tgtID=home, txnID=grant_dbid, opcode=0x02, respErr=0,
                 resp=0, fwdState=0, cBusy=0, dbID=0, pCrdType=0, tagOp=0,
                 traceTag=trace_tag),
        "IHI 0050E.b §13.10.17 Table 13-14 RSP and Table A-8: CompAck "
        "identity, RespErr=OK, applicable 0a fields, and TraceTag=1 only "
        "when every associated grant/data tag is set",
        checked_fields=checked_fields,
    )
    return offer, expectation


def _assert_wrong_parent_field(offer, expectation, first_write, field, wrong_value):
    wrong = replace(
        expectation,
        response=replace(expectation.response, **{field: wrong_value}),
    )
    checker = TxrspChecker()
    checker.expect(offer, wrong)
    if isinstance(offer.payload, PipePayload):
        checker.observe(first_write.pre, pipe_admitted=True)
    else:
        checker.observe(first_write.pre, expect_mshr=True)
    with pytest.raises(AssertionError, match=rf"{offer.uid}.*wrong fields {field}"):
        checker.check_head(first_write.post)


def _register_parent_history(txrsp_env, model, transactions):
    for offer, expectation in transactions:
        model.expect(offer, expectation)
        txrsp_env.expect(offer, expectation)


@pytest.mark.scenario("SC-TXRSP-PIPE-CAPACITY")
async def test_parent_snpresp_consecutive_delivery(txrsp_env, txrsp_model):
    """Send two independent no-data snoop responses on consecutive Pipe edges."""
    history = (
        _parent_snpresp("snoop-0", requester=0x35, home=0x72, snoop_txn=0x125),
        _parent_snpresp("snoop-1", requester=0x36, home=0x72, snoop_txn=0x124),
    )
    _register_parent_history(txrsp_env, txrsp_model, history)
    _, first_write = await _edge(txrsp_env, txrsp_model, Drive(pipe=history[0][0]), pipe_admitted=True)
    await _edge(txrsp_env, txrsp_model, Drive(pipe=history[1][0]), pipe_admitted=True)

    drained = await _finish_drain(txrsp_env, txrsp_model, len(history))
    completions = tuple(cycle.completion for cycle in drained[:len(history)])
    assert tuple(item.uid for item in completions) == tuple(offer.uid for offer, _ in history)
    assert tuple(item.fields for item in completions) == tuple(
        expectation.checked_fields for _, expectation in history
    )

    # Local transport only. Drive defaults do not establish producer status.
    sampler = TxrspCoverage(capture=False)
    deliveries = tuple(
        completion.coverage_delivery(
            _cov["Delivery"], sampler_snapshot_type, sampler_status_type,
            offer_occupancy=index, consume_occupancy=len(history) - index, compared=_PIPE_ADMISSION,
        )
        for index, completion in enumerate(completions)
    )
    for item in deliveries:
        assert item.transport_matched and item.offer.sources == "pipe"
        assert item.offer.status == (sampler_status_type(False, 0, 0, False),) * 4
    sampler.sample_pipe_admission(deliveries[0])
    sampler.sample_pipe_admission(deliveries[1], previous_pipe=deliveries[0])

    # Feed the same real first-write snapshot to independent wrong-result checks.
    offer, correct = history[0]
    for field, value in (
        ("opcode", 0x09), ("resp", 1), ("respErr", 1), ("traceTag", 0),
        ("txnID", correct.response.txnID ^ 1),
    ):
        if field == "txnID":
            wrong = replace(correct, response=replace(correct.response, **{field: value}))
            checker = TxrspChecker()
            checker.expect(offer, wrong)
            checker.observe(first_write.pre, pipe_admitted=True)
            with pytest.raises(AssertionError, match=r"snoop-0.*wrong identity"):
                checker.check_head(first_write.post)
        else:
            _assert_wrong_parent_field(offer, correct, first_write, field, value)


def _check_stall_controls(history, trace):
    """Replay monitor snapshots in isolation. Never sample injected observations."""
    control = TxrspChecker()
    for offer, expected in history:
        control.expect(offer, expected)
    for parent_cycle, cycle in trace.items():
        for edge in (cycle.pre, cycle.post):
            # Perturb only a held field, including on the edge restoring ready.
            if (parent_cycle, edge.phase) in {
                (1232, "post"), (1237, "pre"), (1243, "pre"), (1245, "pre"),
            }:
                index = 0 if parent_cycle <= 1237 else 1
                offer, expected = history[index]
                assert control.pending[0] == offer.uid
                assert edge.out_valid and edge.out_payload.wire_identity == offer.wire_identity
                unchecked = OUTPUT_FIELDS - expected.checked_fields
                assert len(unchecked) == 6
                for name in sorted(unchecked):
                    word = replace(edge.out_payload, **{name: getattr(edge.out_payload, name) ^ 1})
                    assert expected.project(word) == expected.project(edge.out_payload)
                    first = trace[(1212, 1237)[index]].post
                    with pytest.raises(AssertionError) as unstable:
                        control.check_head(replace(edge, out_payload=word))
                    assert str(unstable.value) == (
                        f"UID {offer.uid!r}: unstable head {name} from post cycle {first.cycle} "
                        f"to {edge.phase} cycle {edge.cycle}"
                    )
                with pytest.raises(AssertionError) as missing:
                    control.check_head(replace(edge, out_valid=False))
                assert str(missing.value) == (
                    f"missing valid for UID {offer.uid!r} at {edge.phase} cycle {edge.cycle}"
                )
            if edge.normal_edge:
                completion = control.observe(edge, pipe_admitted=edge.pipe_valid)
                assert completion == cycle.completion
            else:
                control.check_head(edge)
    control.finish()


def _slice_snoop_offers():
    """Slice status.log:5-48,52-53. Offer data and status precede sink scheduling."""
    history = tuple(
        _parent_snpresp(
            f"snoop-admission-{index}", requester=0x35, home=0x72,
            snoop_txn=0x500 + index, tagged=True,
        )
        for index in range(17)
    )
    idle = PipeStatus(0, 0, 0, 0)
    active = PipeStatus(1, 0b010, 0, 0)
    pair = (active, active, idle, idle)
    # The inactive first slot still carries channel 010 at both Q15 offers.
    single = (PipeStatus(0, 0b010, 0, 0), active, idle, idle)
    return history, pair, single


def _check_full_release_schedule(trace, full_edges, receipts, capsys):
    """Join Slice request admissions to the leaf monitor without retiming either."""
    # status.log:1-48,51. Only these request transfers are upstream observations.
    # The replay starts at 1212, with three requests already in flight.
    admitted = dict(zip((*range(1209, 1225), 1238), range(0x500, 0x511), strict=True))
    flight = [admitted[t] for t in range(1209, 1212)]
    releases = []
    for t, cycle in trace.items():
        pre = cycle.pre
        if t in admitted:
            flight.append(admitted[t])
        if pre.pipe_valid:
            assert flight and flight.pop(0) == pre.pipe_payload.txnID
        assert not pre.mshr_valid and not pre.accepts_mshr
        if t in full_edges:
            assert not flight and not pre.pipe_valid
            if pre.consumes:
                releases.append(t)
        if 1238 <= t <= 1240:
            assert flight == [0x510] and not pre.pipe_valid and not pre.consumes
    assert not flight and releases == [1237, 1245]

    # Readiness here is a leaf observation under the replay's idle inputs.
    # The parent probe did not trace direct MSHR valid/ready or idle status.
    for old, t in zip(receipts[:2], releases, strict=True):
        held, pop = full_edges[t - 1], full_edges[t]
        following = trace[t + 1].pre
        assert held.out_valid and not held.out_ready and held.out_payload == pop.out_payload
        assert pop.pop and pop.sources == "none" and old.consume_q == pop.occupancy == 16
        assert old.completion.edge == trace[t].pre and old.compared_fields == OUTPUT_FIELDS
        assert following.normal_edge and following.epoch == pop.epoch
        assert following.cycle == pop.cycle + 1 and not following.pipe_valid
        assert following.out_valid and following.consumes == (t == 1245)
        assert not pop.mshr_ready and not following.mshr_ready
        with capsys.disabled():
            print(f"TXRSP full release N={t} old={old.completion.uid} "
                  f"N+1 Q=15 pipe={int(following.pipe_valid)} "
                  f"mshr_valid/ready={int(following.mshr_valid)}/{int(following.mshr_ready)} "
                  f"sink_pop={int(following.consumes)}")

    # All non-timing conditions hold for 510. Exercise the actual sampler in
    # isolation so an accidental 'later' in place of 'next' fails this test.
    tail = receipts[-1]
    done = tail.completion
    assert done.accepted.edge == trace[1241].pre and done.edge == trace[1260].pre
    assert done.accepted.edge.pipe_payload.txnID == 0x510
    assert done.uid != receipts[0].completion.uid and tail.compared_fields == OUTPUT_FIELDS
    compared = frozenset({"CP-TXRSP-FULL"})
    delivery = _cov["Delivery"](
        done.edge.coverage_snapshot(sampler_snapshot_type, sampler_status_type,
                                    occupancy=tail.consume_q),
        done.accepted.edge.coverage_snapshot(sampler_snapshot_type, sampler_status_type,
                                             occupancy=tail.offer_q),
        done.uid, compared, tail.compared_fields, tail.write_number, tail.read_number,
    )
    pop = full_edges[1237]
    assert delivery.matched and delivery.offer.sources == delivery.source == "pipe"
    assert delivery.offer.occupancy == 15 and delivery.offer.epoch == pop.epoch
    delta = delivery.offer.cycle - pop.cycle
    assert delta == 4
    probe = TxrspCoverage(capture=False)
    for snapshot in full_edges.values():
        probe.sample_edge(snapshot, compared=compared)
    probe.sample_consumption(delivery, full_pop=pop)
    storage = probe.groups["G-TXRSP-STORAGE"].report()
    counts = next(p["counts"] for p in storage["points"] if p["name"] == "full_boundary")
    assert counts == {"held": 12, "old_pop": 2, "capacity_reused": 0}
    with capsys.disabled():
        print(f"TXRSP strict reuse uid={done.uid} snoop=1238 pipe=1241 "
              f"delta={delta} fields={len(delivery.fields)} isolated={counts}")
    return admitted


def _check_slice_controls(requests, trace, items):
    """Corrupt only isolated copies of the pre-sampling records."""
    from suites.cache.l2.testbenches.txrsp.checker import check_slice_replay

    def reject(index, reason, **changes):
        mutated = list(items)
        mutated[index] = replace(items[index], offer=replace(items[index].offer, **changes))
        with pytest.raises(AssertionError, match=reason):
            check_slice_replay(requests, trace, mutated)

    check_slice_replay(requests, trace, items)
    idle = (sampler_status_type(False, 0, 0, False),) * 4
    reject(15, "Slice 1227 snoop-admission-15 slot 1", status=items[14].offer.status)
    reject(13, "Slice 1225 snoop-admission-13 slot 1", status=idle, block_mshr=False)
    reject(13, "Slice 1225 snoop-admission-13 blocks", block_mshr=False)
    reject(16, "Slice 1241 snoop-admission-16 cycle", cycle=items[15].offer.cycle)
    reject(15, "Slice 1227 snoop-admission-15 Pipe TxnID", pipe_payload=items[16].offer.pipe_payload)

    # Exchange both identities, keeping Q, status and edge times in place.
    swapped = list(items)
    for i, j in ((15, 16), (16, 15)):
        here, other = items[i], items[j]
        assert here.offer.occupancy == other.offer.occupancy == 15
        assert here.offer.status == other.offer.status
        swapped[i] = replace(
            here, uid=other.uid,
            offer=replace(here.offer, pipe_uid=other.uid, pipe_payload=other.offer.pipe_payload),
            edge=replace(here.edge, out_payload=other.edge.out_payload),
        )
    with pytest.raises(AssertionError, match="Slice 1227 snoop-admission-15 UID"):
        check_slice_replay(requests, trace, swapped)
    check_slice_replay(requests, trace, items)


@pytest.mark.scenario("SC-TXRSP-PIPE-CAPACITY")
async def test_parent_snpresp_pipe_admission_at_q13_and_q15(txrsp_env, txrsp_model, capsys):
    """Replay the Slice status.log offer edges and status-probe.sv sink schedule."""
    history, pair, single = _slice_snoop_offers()
    pairs = await _isolated_heads(txrsp_env, txrsp_model, history)
    fifo = PairedFifo(pairs)
    _register_parent_history(txrsp_env, txrsp_model, history)
    expected_uids = tuple(offer.uid for offer, _ in history)
    assert len(set(expected_uids)) == len({o.wire_identity for o, _ in history}) == 17
    arrivals = dict(zip((*range(1212, 1228), 1241), history, strict=True))
    target_edges = {1225: (13, True, False), 1227: (15, True, True), 1241: (15, True, True)}
    writes = {}
    reads = {}
    pending = []
    trace = {}
    full_edges = {}
    for parent_cycle in range(1212, 1269):
        # The leaf has no count or Pipe ready pin. Track qualified offers
        # and actual transfers independently of the planned FIFO.
        q = len(pending)
        assert q == len(writes) - len(reads) == len(txrsp_model.pending)
        ready = parent_cycle == 1237 or parent_cycle >= 1245
        if parent_cycle in arrivals:
            offer, _ = arrivals[parent_cycle]
            assert q < 16
            status = pair if parent_cycle <= 1226 else single
            drive = Drive(pipe=offer, status=status, out_ready=ready)
        else:
            drive = Drive(out_ready=ready)
        plan, actual = await _edge(
            txrsp_env, txrsp_model, drive, pressure=drive.pipe is not None,
            pipe_admitted=drive.pipe is not None,
        )
        pre = actual.pre
        fifo.observe(actual)
        assert pre.normal_edge and not pre.mshr_valid and pre.out_ready == ready
        assert pre.out_valid == bool(pending)
        assert pre.pipe_valid == (parent_cycle in arrivals)
        assert pre.consumes == (parent_cycle == 1237 or 1245 <= parent_cycle <= 1260)
        trace[parent_cycle] = actual
        if q == 16:
            assert not pre.pipe_valid
            assert pending[0] == expected_uids[len(reads)]
            assert pre.out_payload.wire_identity == history[len(reads)][0].wire_identity
            full_edges[parent_cycle] = pre.coverage_snapshot(
                sampler_snapshot_type, sampler_status_type, occupancy=q,
            )
            if not ready:
                assert actual.completion is None
                assert actual.post.out_valid and not actual.post.out_ready
            else:
                assert pre.consumes and actual.completion.uid == pending[0]
                assert actual.post.out_valid and pending[1] == expected_uids[len(reads) + 1]
                assert actual.post.out_payload.wire_identity == history[len(reads) + 1][0].wire_identity
        if parent_cycle in (1236, 1244):
            assert q == 16 and pre.block_mshr and pre.block_sink_b
        if pre.pipe_valid:
            assert not pre.out_ready and pre.status == drive.status
            assert pre.pipe_uid == plan.accepted.offer.uid == drive.pipe.uid
            assert pre.pipe_uid not in writes
            if parent_cycle in target_edges:
                assert (q, pre.block_mshr, pre.block_sink_b) == target_edges[parent_cycle]
            if parent_cycle == 1226:
                assert q == 14 and pre.block_mshr and pre.block_sink_b
            writes[pre.pipe_uid] = (parent_cycle, pre, q)
            pending.append(pre.pipe_uid)
        if pre.consumes:
            item = actual.completion
            assert item.uid == pending.pop(0) == plan.due.offer.uid
            assert item.edge == pre and item.accepted.edge == writes[item.uid][1]
            assert item.fields == history[len(reads)][1].checked_fields
            assert item.uid not in reads
            reads[item.uid] = (parent_cycle, item, q)
        else:
            assert actual.completion is None
        assert tuple(pending) == txrsp_env.pending == tuple(e.offer.uid for e in txrsp_model.pending)
        if parent_cycle > 1260:
            assert not pending and not pre.out_valid and not actual.post.out_valid

    assert tuple(writes) == tuple(reads) == expected_uids
    assert list(full_edges) == [*range(1228, 1238), *range(1242, 1246)]
    assert len({(s.epoch, s.cycle) for s in full_edges.values()}) == 14
    txrsp_env.finish()
    txrsp_model.finish()
    receipts = fifo.finish()
    assert (fifo.peak, fifo.stalls, fifo.overlaps, fifo.quiet) == (16, 31, 0, 8)
    requests = _check_full_release_schedule(trace, full_edges, receipts, capsys)
    assert fifo.writes[-1][1] - fifo.reads[0][1] == 4
    _check_fifo_faults(pairs, trace, history)
    with capsys.disabled():
        print(f"TXRSP paired FIFO isolated={len(pairs)} writes={len(fifo.writes)} "
              f"reads={len(fifo.reads)} peak={fifo.peak} stalls={fifo.stalls} "
              f"overlaps={fifo.overlaps} quiet={fifo.quiet} relative_bits=62 reentry=+4")
        print(f"TXRSP paired FIFO rejected uid={pairs[-1][0].uid} "
              f"post={trace[1259].post.cycle} dbID xor=0x800, wrong identity, missing valid")
    _check_stall_controls(history, trace)
    for index, (start, full, pop) in enumerate(((1212, 1228, 1237), (1237, 1242, 1245))):
        first = trace[start].post
        release = trace[pop]
        assert first.out_valid and first.out_payload.wire_identity == history[index][0].wire_identity
        assert reads[expected_uids[index]][0] == pop
        assert first.out_payload.txnID == 0x500 + index
        assert release.post.out_payload.txnID == 0x501 + index
        assert len(OUTPUT_FIELDS) == 12
        assert {name for name, _ in first.out_payload.items()} == OUTPUT_FIELDS
        for parent_cycle in range(full, pop + 1):
            snapshot = full_edges[parent_cycle]
            assert snapshot.normal_edge and snapshot.epoch == first.epoch
            assert snapshot.occupancy == 16 and snapshot.sources == "none"
            assert snapshot.out_valid and snapshot.pop == (parent_cycle == pop)
            assert snapshot.out_payload == first.out_payload.items()
            if parent_cycle < pop:
                assert trace[parent_cycle].post.out_payload == first.out_payload
        with capsys.disabled():
            print(f"TXRSP stable txn={first.out_payload.txnID:#x} from_post={start} "
                  f"full_stalls={full}..{pop - 1} pop_pre={pop} "
                  f"ticks={first.native_tick}..{release.pre.native_tick} "
                  f"next={release.post.out_payload.txnID:#x} "
                  f"temporal_fields={len(OUTPUT_FIELDS)} absolute_fields={len(release.completion.fields)}")

    # Only the two edge properties qualify. No Q16 offer or next-edge reuse.
    # Wait for the entire real drain and the isolated controls before sampling.
    deliveries = []
    for uid, receipt in zip(expected_uids, receipts, strict=True):
        _, _, offer_q = writes[uid]
        _, completion, consume_q = reads[uid]
        assert receipt.completion == completion and receipt.compared_fields == OUTPUT_FIELDS
        assert (receipt.offer_q, receipt.consume_q) == (offer_q, consume_q)
        delivery = completion.coverage_delivery(
            _cov["Delivery"], sampler_snapshot_type, sampler_status_type,
            offer_occupancy=offer_q, consume_occupancy=consume_q, compared=_PIPE_ADMISSION,
        )
        assert delivery.transport_matched and delivery.offer.sources == "pipe"
        assert not delivery.offer.out_ready
        deliveries.append(delivery)
    _check_slice_controls(requests, trace, tuple(deliveries))
    with capsys.disabled():
        print("TXRSP Slice checked=17 rejected=6 slots=1226->1227,1225-idle "
              "swap=1227/1241 block=1225 cycle=1241 txn=1227 before sampling")
    sampler = TxrspCoverage()
    for snapshot in full_edges.values():
        sampler.sample_edge(snapshot, compared=frozenset({"CP-TXRSP-FULL"}))
    previous_pipe = None
    for delivery in deliveries:
        uid = delivery.uid
        start, _, offer_q = writes[uid]
        end, _, consume_q = reads[uid]
        sampler.sample_pipe_admission(delivery, previous_pipe=previous_pipe)
        previous_pipe = delivery
        with capsys.disabled():
            print(f"TXRSP {uid} parent_offer={start} pre_q={offer_q} "
                  f"parent_pop={end} pop_q={consume_q} transport_matched=True")
    with capsys.disabled():
        print("TXRSP Pipe admission ledger: admitted=17 dequeued=17 quiet_tail=8")
        print("TXRSP Pipe admission bins:", sampler.groups["G-TXRSP-PIPE"].report())
        print("TXRSP full edges:", sampler.groups["G-TXRSP-STORAGE"].report())


@pytest.mark.scenario("SC-TXRSP-EMPTY-FIRST", "SC-TXRSP-INVALID-LEAF")
@pytest.mark.parametrize("source", ("pipe", "mshr"))
async def test_parent_legal_empty_first_and_after_drain(txrsp_env, txrsp_model, source):
    """Check non-flowing empty-first edges using each parent-legal response source."""
    if source == "pipe":
        make_offer = lambda uid, number: _parent_snpresp(
            uid, requester=0x35 + number, home=0x72, snoop_txn=0x125 + number,
            tagged=True,
        )
    else:
        make_offer = lambda uid, number: _parent_compack(
            uid, home=0x73, grant_dbid=0x340 + number, associated_tags_set=True,
        )

    first = make_offer(f"empty-initial-{source}", 0)
    second = make_offer(f"empty-drained-{source}", 1)
    history = (first, second)
    _register_parent_history(txrsp_env, txrsp_model, history)

    def submit(transaction):
        offer, _ = transaction
        if isinstance(offer.payload, PipePayload):
            return Drive(pipe=offer, out_ready=True), {"pipe_admitted": True}
        return Drive(mshr=offer, out_ready=True), {"expect_mshr": True}

    initial_drive, initial_kwargs = submit(first)
    initial_plan, initial_write = await _edge(
        txrsp_env, txrsp_model, initial_drive, **initial_kwargs,
    )
    assert initial_plan.pre_head is None
    assert not initial_write.pre.out_valid and not initial_write.pre.consumes
    assert initial_write.post.out_valid
    assert first[1].project(initial_write.post.out_payload) == first[1].project(first[1].response)
    assert initial_write.completion is None

    _, first_read = await _edge(txrsp_env, txrsp_model, Drive(out_ready=True))
    assert first_read.completion.uid == first[0].uid
    assert first_read.completion.fields == first[1].checked_fields
    assert first_read.pre.out_payload == first[1].response

    for _ in range(2):
        _, empty = await _edge(txrsp_env, txrsp_model, Drive(out_ready=True))
        assert not empty.pre.out_valid and not empty.pre.consumes
        assert empty.completion is None

    drained_drive, drained_kwargs = submit(second)
    drained_plan, drained_write = await _edge(
        txrsp_env, txrsp_model, drained_drive, **drained_kwargs,
    )
    assert drained_plan.pre_head is None
    assert not drained_write.pre.out_valid and not drained_write.pre.consumes
    assert drained_write.post.out_valid
    assert second[1].project(drained_write.post.out_payload) == second[1].project(second[1].response)
    assert drained_write.completion is None

    _assert_wrong_parent_field(
        second[0], second[1], drained_write, "opcode", 0x09 if source == "pipe" else 0x03,
    )
    if source == "mshr":
        _assert_wrong_parent_field(second[0], second[1], drained_write, "respErr", 1)
        _assert_wrong_parent_field(second[0], second[1], drained_write, "pCrdType", 1)
        _assert_wrong_parent_field(second[0], second[1], drained_write, "tagOp", 1)
        _assert_wrong_parent_field(second[0], second[1], drained_write, "traceTag", 0)

    _, second_read = await _edge(txrsp_env, txrsp_model, Drive(out_ready=True))
    assert second_read.completion.uid == second[0].uid
    assert second_read.completion.fields == second[1].checked_fields
    assert second_read.pre.out_payload == second[1].response
    assert second_read.completion.uid != first_read.completion.uid

    for _ in range(2):
        _, empty = await _edge(txrsp_env, txrsp_model, Drive(out_ready=True))
        assert not empty.pre.out_valid and not empty.pre.consumes
        assert empty.completion is None
    txrsp_env.finish()
    txrsp_model.finish()


def _compack_wait_history():
    fillers = tuple(
        _parent_compack(
            f"grant-{index}", home=0x73, grant_dbid=0x340 + index,
            associated_tags_set=index % 2 == 1,
        )
        for index in range(13)
    )
    snoop, snoop_expected = _parent_snpresp(
        "snoop-before-wait", requester=0x35, home=0x72, snoop_txn=0x535,
    )
    waiter, waiter_expected = _parent_compack(
        "waiting-grant", home=0x73, grant_dbid=0x55a, associated_tags_set=True,
    )
    return (*fillers, (snoop, snoop_expected), (waiter, waiter_expected))


@pytest.mark.scenario("SC-TXRSP-MSHR-WAIT-NEXT")
async def test_parent_compack_wait_and_retire(txrsp_env, txrsp_model):
    """Keep a completed-grant CompAck pending until the MSHR can handshake."""
    model = txrsp_model
    history = _compack_wait_history()
    *fillers, (snoop, snoop_expected), (waiter, waiter_expected) = history
    _register_parent_history(txrsp_env, model, history)

    for offer, _ in fillers:
        await _edge(txrsp_env, model, Drive(mshr=offer), expect_mshr=True)
    await _edge(txrsp_env, model, Drive(pipe=snoop), pipe_admitted=True)

    # Pinned TXRSP.scala 48–80 sets the local ready schedule. The selected
    # CompAck stays valid with the same payload over the blocked pop.
    _, wait = await _edge(txrsp_env, model, Drive(mshr=waiter), expect_mshr=False)
    _, release = await _edge(txrsp_env, model, Drive(mshr=waiter, out_ready=True), expect_mshr=False)
    assert release.completion.uid == fillers[0][0].uid
    assert release.post.mshr_ready
    _, accepted = await _edge(txrsp_env, model, Drive(mshr=waiter), expect_mshr=True)

    drained = await _finish_drain(txrsp_env, model, 14)
    completions = tuple(cycle.completion for cycle in drained[:14])
    assert tuple(item.uid for item in completions) == (
        *(offer.uid for offer, _ in fillers[1:]), snoop.uid, waiter.uid,
    )
    assert completions[-2].fields == snoop_expected.checked_fields
    assert completions[-1].fields == waiter_expected.checked_fields
    assert completions[-1].accepted.edge == accepted.pre

    sampler = TxrspCoverage()
    # Local transport only. Drive defaults do not establish producer status.
    snoop_delivery = completions[-2].coverage_delivery(
        _cov["Delivery"], sampler_snapshot_type, sampler_status_type,
        offer_occupancy=13, consume_occupancy=2, compared=_PIPE_ADMISSION,
    )
    assert snoop_delivery.transport_matched and snoop_delivery.offer.sources == "pipe"
    assert snoop_delivery.offer.status == (sampler_status_type(False, 0, 0, False),) * 4
    TxrspCoverage(capture=False).sample_pipe_admission(snoop_delivery)
    delivery = completions[-1].coverage_delivery(
        _cov["Delivery"], sampler_snapshot_type, sampler_status_type,
        offer_occupancy=13, consume_occupancy=1, compared=_MSHR_HANDSHAKE,
    )
    wait_pre = wait.pre.coverage_snapshot(sampler_snapshot_type, sampler_status_type, occupancy=14)
    release_pre = release.pre.coverage_snapshot(sampler_snapshot_type, sampler_status_type, occupancy=14)
    release_post = release.post.coverage_snapshot(sampler_snapshot_type, sampler_status_type, occupancy=13)
    for snapshot in (wait_pre, release_pre, delivery.offer):
        sampler.sample_edge(snapshot, compared=_MSHR_HANDSHAKE)
    sampler.sample_wait_recovery(
        wait_pre, release_pre, release_post, delivery.offer, compared=_MSHR_HANDSHAKE, delivery=delivery,
    )


def _check_wait_ledger(prefix, waiter, window):
    """Reconstruct pending UIDs from pre-edge handshakes alone."""
    queue = list(prefix)
    pops, writes = [], []
    first = window[0][0].pre
    for index, (cycle, pending) in enumerate(window):
        pre, post = cycle.pre, cycle.post
        assert pre.normal_edge and post.phase == "post" and not post.reset, "phase"
        assert pre.cycle == post.cycle == first.cycle + index, "cycle"
        assert pre.epoch == post.epoch == first.epoch
        assert post.native_tick > pre.native_tick
        for edge in (pre, post):
            assert edge.mshr_valid and not edge.pipe_valid and edge.status == Drive().status
            assert (edge.mshr_uid, edge.mshr_payload) == (waiter.uid, waiter.payload)
            assert edge.out_valid and edge.out_ready == pre.out_ready
        assert pre.out_payload.wire_identity == queue[0].wire_identity
        if pre.out_valid and pre.out_ready:
            pops.append(pre.cycle)
            old = queue.pop(0)
            assert cycle.completion.edge == pre and cycle.completion.uid == old.uid
        else:
            assert cycle.completion is None
            assert pre.out_payload == post.out_payload
        if pre.mshr_valid and pre.mshr_ready:
            writes.append(pre.cycle)
            queue.append(waiter)
        assert not post.accepts_mshr and not post.consumes
        assert pending == tuple(offer.uid for offer in queue), "pending UID ledger"
        assert post.out_payload.wire_identity == queue[0].wire_identity
    assert pops == [first.cycle + len(window) - 2]
    assert writes == [pops[0] + 1], "waiter acceptance"
    return pops[0]


def _same_wait_state(left, right):
    """Equal occupied histories and active inputs must give the same outputs."""
    assert left.status == right.status and not left.pipe_valid and not right.pipe_valid
    assert left.mshr_valid and right.mshr_valid and left.mshr_payload == right.mshr_payload
    assert left.out_valid and right.out_valid
    assert left.out_payload == right.out_payload, "wait head"
    for field in ("mshr_ready", "block_mshr", "block_sink_b"):
        assert getattr(left, field) == getattr(right, field), field


async def _wait_arm(txrsp_env, model, history, waits, capsys):
    _register_parent_history(txrsp_env, model, history)
    prefix = tuple(offer for offer, _ in history[:-1])
    waiter = history[-1][0]
    writes = []
    for offer in prefix:
        pipe = isinstance(offer.payload, PipePayload)
        drive = Drive(pipe=offer) if pipe else Drive(mshr=offer)
        _, fill = await _edge(txrsp_env, model, drive, pipe_admitted=pipe,
                              expect_mshr=None if pipe else True)
        assert (fill.pre.pipe_valid, fill.pre.accepts_mshr) == (pipe, not pipe)
        assert not fill.pre.consumes and fill.completion is None
        writes.append(fill.pre)
    assert len(prefix) == 14 and txrsp_env.pending == tuple(x.uid for x in prefix)

    # The selected 14/13 schedule exercises a closure candidate. Check its
    # consequences separately using the actual transfers in each arm.
    window = []
    for i in range(waits + 2):
        _, cycle = await _edge(txrsp_env, model, Drive(mshr=waiter, out_ready=i == waits),
                               expect_mshr=i == waits + 1)
        assert txrsp_env.pending == tuple(x.offer.uid for x in model.pending)
        window.append((cycle, txrsp_env.pending))
    pop = _check_wait_ledger(prefix, waiter, window)
    release, accept = (item[0] for item in window[-2:])
    assert not release.pre.mshr_ready and release.post.mshr_ready
    assert accept.pre.mshr_ready and not accept.pre.out_ready
    assert [len(pending) for _, pending in window] == [14] * waits + [13, 14]
    for cycle, _ in window[:-2]:
        _same_wait_state(cycle.pre, cycle.post)
        _same_wait_state(cycle.post, release.pre)
    _same_wait_state(release.post, accept.pre)
    writes.append(accept.pre)

    drain = await _finish_drain(txrsp_env, model, 14)
    assert all(x.pre.out_ready and not x.pre.pipe_valid and not x.pre.mshr_valid for x in drain)
    assert all(not x.pre.out_valid and not x.post.out_valid for x in drain[-2:])
    reads = [release.completion, *(x.completion for x in drain[:-2])]
    for (offer, expected), write, read in zip(history, writes, reads, strict=True):
        assert read.uid == offer.uid and read.accepted.offer == offer
        assert read.accepted.edge == write and read.edge.cycle > write.cycle
        assert read.fields == expected.checked_fields
        assert expected.project(read.edge.out_payload) == expected.project(expected.response)
    assert sum(x.uid == waiter.uid for x in reads) == 1
    controls = [(e.mshr_ready, e.block_mshr, e.block_sink_b)
                for e in (release.pre, release.post, accept.pre)]
    with capsys.disabled():
        print(f"TXRSP waits={waits} epoch={release.pre.epoch} start={writes[0].cycle} "
              f"pop={pop} accept={accept.pre.cycle} last={reads[-1].edge.cycle} "
              f"pending={[len(q) for _, q in window]} ordered={len(reads)} quiet=2 controls={controls}")
    return window, tuple(x.edge.out_payload for x in reads), pop - writes[0].cycle


@pytest.mark.scenario("SC-TXRSP-MSHR-WAIT-NEXT", "SC-TXRSP-FLOW-LIMIT-LEAF")
async def test_compack_release_shift(txrsp_env, txrsp_model, capsys):
    """Insert one blocked edge before the pop, then align on the actual pop."""
    history = _compack_wait_history()
    assert len({x.wire_identity for x, _ in history}) == len(history)
    early, words, offset = await _wait_arm(txrsp_env, txrsp_model, history, 1, capsys)
    cancelled = txrsp_model.assert_reset()
    assert not cancelled
    reset = await txrsp_env.reset(hold_cycles=1)
    txrsp_model.release_reset()
    assert reset.released.epoch == txrsp_model.epoch == reset.before.epoch + 1
    assert not reset.before.out_valid and not reset.released.out_valid
    repeated = tuple((replace(x, uid=("late", x.uid)), expected) for x, expected in history)
    late, shifted, later = await _wait_arm(txrsp_env, txrsp_model, repeated, 2, capsys)
    assert later == offset + 1
    for (left, q1), (right, q2) in zip(early, late[1:], strict=True):
        assert q1 == tuple(uid for _, uid in q2)
        for a, b in ((left.pre, right.pre), (left.post, right.post)):
            assert a.phase == b.phase and a.out_ready == b.out_ready
            _same_wait_state(a, b)
    _compare_fifo_outputs(words, shifted)

    # Mutations stay in detached observations and ledger copies.
    prefix = tuple(x for x, _ in history[:-1])
    waiter = history[-1][0]
    release, pending = early[-2]
    with pytest.raises(AssertionError, match="phase"):
        wrong = replace(release, pre=release.post)
        _check_wait_ledger(prefix, waiter, [early[0], (wrong, pending), early[-1]])
    for i in range(len(early)):
        broken = early.copy()
        cycle, pending = broken[i]
        broken[i] = (cycle, pending + (waiter.uid,))
        with pytest.raises(AssertionError, match="pending UID ledger"):
            _check_wait_ledger(prefix, waiter, broken)
    for field in ("mshr_ready", "block_mshr", "block_sink_b"):
        changed = replace(release.post, **{field: not getattr(release.post, field)})
        with pytest.raises(AssertionError, match=field):
            _same_wait_state(changed, late[-2][0].post)
    with capsys.disabled():
        print("TXRSP release aligned, 15x12 transport, rejected phase, early/duplicate "
              "accounting and three control flips")


def _parent_fifo_history():
    history = []
    for number in range(1, 35):
        if number % 2:
            transaction = _parent_compack(
                f"grant-{number}", home=0x73, grant_dbid=0x610 + number,
                associated_tags_set=(number // 2) % 2 == 1,
            )
        else:
            transaction = _parent_snpresp(
                f"snoop-{number}", requester=0x35, home=0x72, snoop_txn=0x510 + number,
            )
        history.append(transaction)
    return tuple(history)


@pytest.mark.scenario("SC-TXRSP-CONCURRENT-OLD-NEW", "SC-TXRSP-WRAP-AGE")
async def test_parent_fifo_q1_across_two_read_and_write_wraps(txrsp_env, txrsp_model, capsys):
    """Check the leaf FIFO at Q<=1 using only parent-legal response projections."""
    history = _parent_fifo_history()
    pairs = await _isolated_heads(txrsp_env, txrsp_model, history)
    fifo = PairedFifo(pairs)
    _register_parent_history(txrsp_env, txrsp_model, history)
    assert len({offer.wire_identity for offer, _ in history}) == len(history)

    drives = []
    for number, (offer, _) in enumerate(history, start=1):
        if number in (16, 32):
            # Hold the old head, then read it alone. The next write starts
            # empty even with ready high, so each read wrap occurs later.
            drives.extend((Drive(), Drive(out_ready=True)))
        if isinstance(offer.payload, PipePayload):
            drives.append(Drive(pipe=offer, out_ready=True))
        else:
            drives.append(Drive(mshr=offer, out_ready=True))
    drives.extend([Drive(out_ready=True)] * 3)  # last head, then two empty edges

    writes = []
    reads = []
    cycles = []
    for drive in drives:
        plan, cycle = await _edge(
            txrsp_env, txrsp_model, drive, pipe_admitted=drive.pipe is not None,
            expect_mshr=True if drive.mshr is not None else None,
        )
        fifo.observe(cycle)
        pre, post = cycle.pre, cycle.post
        cycles.append(cycle)
        assert len(txrsp_model.pending) <= 1
        if pre.pipe_valid or pre.accepts_mshr:
            uid = pre.pipe_uid if pre.pipe_valid else pre.mshr_uid
            writes.append((uid, pre))
        if pre.consumes:
            assert cycle.completion is not None
            reads.append(cycle.completion)
        else:
            assert cycle.completion is None
        if pre.consumes and plan.accepted is not None:
            # Q=1 replacement must show the old label pre-edge and the new
            # label post-edge, with no bypass of the old head.
            assert pre.out_payload.wire_identity != post.out_payload.wire_identity
            assert post.out_payload.wire_identity == plan.accepted.offer.wire_identity

    expected_order = [offer.uid for offer, _ in history]
    assert [uid for uid, _ in writes] == expected_order
    assert [item.uid for item in reads] == expected_order
    for (_, write), read, (_, expectation) in zip(writes, reads, history, strict=True):
        assert read.accepted.edge == write
        assert write.cycle < read.edge.cycle
        assert read.fields == expectation.checked_fields
    for wrap in (16, 32):
        _, write = writes[wrap - 1]
        assert reads[wrap - 2].edge.cycle < write.cycle < reads[wrap - 1].edge.cycle
        assert not write.out_valid and write.out_ready
        assert not write.consumes
    for empty in cycles[-2:]:
        assert empty.pre.out_ready and not empty.pre.out_valid and not empty.post.out_valid
        assert not empty.pre.pipe_valid and not empty.pre.mshr_valid
    txrsp_env.finish()
    txrsp_model.finish()
    fifo.finish()
    assert (fifo.peak, fifo.stalls, fifo.overlaps, fifo.quiet) == (1, 2, 31, 2)
    with capsys.disabled():
        print(f"TXRSP paired FIFO isolated={len(pairs)} writes={len(fifo.writes)} "
              f"reads={len(fifo.reads)} peak={fifo.peak} stalls={fifo.stalls} "
              f"overlaps={fifo.overlaps} quiet={fifo.quiet} relative_bits=62")

    # Reuse the short initial history as a checker control. Inject the old
    # valid response into the post-edge observation of the Q=1 replacement.
    first, overlap = cycles[:2]
    checker = TxrspChecker()
    for offer, expectation in history[:2]:
        checker.expect(offer, expectation)
    checker.observe(first.pre, expect_mshr=True)
    checker.check_head(first.post)
    checker.observe(overlap.pre, pipe_admitted=True)
    checker.check_head(overlap.post)
    stale_head = replace(overlap.post, out_payload=overlap.pre.out_payload)
    with pytest.raises(AssertionError, match=r"snoop-2.*wrong identity"):
        checker.check_head(stale_head)

    _sample_checked_storage(fifo, capsys)
    # Log the narrower absolute protocol comparisons separately.
    with capsys.disabled():
        for number in (15, 16, 17, 31, 32, 33):
            uid, write = writes[number - 1]
            read = reads[number - 1]
            payload = dict(read.edge.out_payload.items())
            checked = {field: payload[field] for field in sorted(read.fields)}
            source = "pipe" if write.pipe_valid else "mshr"
            print(
                f"TXRSP leaf FIFO write={number} read={number} uid={uid} source={source} "
                f"write_cycle={write.cycle} write_tick={write.native_tick} "
                f"read_cycle={read.edge.cycle} read_tick={read.edge.native_tick} checked={checked}"
            )
        print(f"TXRSP leaf FIFO closed: writes={len(writes)} reads={len(reads)} empty_edges=2")


_WRAP_NEIGHBORS = (15, 16, 17, 31, 32, 33)


async def _run_fifo_arm(txrsp_env, model, history, *, stalled, capsys):
    """Start empty and retain each monitored input and its eventual completion."""
    assert not txrsp_env.pending and not model.pending
    _register_parent_history(txrsp_env, model, history)
    accepted = []
    delivered = []
    previous_head = None
    holds = 0
    for number, (offer, _) in enumerate(history, 1):
        if stalled and number - 1 in _WRAP_NEIGHBORS:
            for _ in range(2):
                _, hold = await _edge(txrsp_env, model)
                assert hold.pre.out_valid and hold.post.out_valid
                assert not hold.pre.out_ready and not hold.pre.consumes
                assert not hold.pre.mshr_valid and not hold.pre.pipe_valid
                assert hold.completion is None and txrsp_env.pending == (accepted[-1].uid,)
                assert hold.pre.out_payload == hold.post.out_payload == previous_head
                holds += 1

        pipe = isinstance(offer.payload, PipePayload)
        drive = Drive(pipe=offer, out_ready=True) if pipe else Drive(mshr=offer, out_ready=True)
        _, cycle = await _edge(txrsp_env, model, drive, pipe_admitted=pipe,
                               expect_mshr=None if pipe else True)
        pre, post = cycle.pre, cycle.post
        assert pre.normal_edge and pre.out_ready and pre.epoch == model.epoch
        assert (pre.pipe_valid, pre.accepts_mshr) == (pipe, not pipe)
        captured = (Offer(pre.pipe_uid, pre.pipe_payload) if pipe
                    else Offer(pre.mshr_uid, pre.mshr_payload))
        assert captured == offer
        if accepted:
            assert pre.consumes and pre.out_payload == previous_head
            assert cycle.completion.uid == accepted[-1].uid
            assert pre.out_payload.wire_identity == accepted[-1].wire_identity
            delivered.append(cycle.completion)
        else:
            assert not pre.out_valid and not pre.consumes and cycle.completion is None
        accepted.append(captured)
        assert post.out_valid and post.out_payload.wire_identity == captured.wire_identity
        assert txrsp_env.pending == (captured.uid,) and len(model.pending) == 1
        previous_head = post.out_payload

    final, *quiet = await _finish_drain(txrsp_env, model, 1)
    assert final.pre.consumes and final.pre.out_payload == previous_head
    delivered.append(final.completion)
    for cycle in quiet:
        assert cycle.pre.out_ready and not cycle.pre.out_valid and not cycle.post.out_valid
        assert not cycle.pre.mshr_valid and not cycle.pre.pipe_valid
    assert len(quiet) == 2 and holds == (12 if stalled else 0)
    assert len(accepted) == len(delivered) == len({item.uid for item in delivered}) == 34
    assert not txrsp_env.pending and not model.pending
    for item, (offer, expected) in zip(delivered, history, strict=True):
        assert item.uid == offer.uid and item.accepted.offer == offer
        assert item.accepted.edge.epoch == item.edge.epoch == model.epoch
        assert item.accepted.edge.cycle < item.edge.cycle and item.edge.consumes
        assert _RSP_IDENTITY <= item.fields == expected.checked_fields < OUTPUT_FIELDS
        assert expected.project(item.edge.out_payload) == expected.project(expected.response)
    with capsys.disabled():
        boundaries = [(n, delivered[n-1].accepted.edge.cycle, delivered[n-1].edge.cycle)
                      for n in _WRAP_NEIGHBORS]
        print(f"TXRSP paired epoch={model.epoch} accepted=34 delivered=34 holds={holds} "
              f"quiet=2 (ordinal,write,read)={boundaries}")
    return tuple(accepted), tuple(item.edge.out_payload for item in delivered)


def _compare_fifo_outputs(reference, observed):
    """Compare delivered words by ordinal. Neither arm supplies absolute field values."""
    for number, (left, right) in enumerate(zip(reference, observed, strict=True), 1):
        assert {key for key, _ in left.items()} == OUTPUT_FIELDS
        if left.wire_identity != right.wire_identity:
            raise AssertionError(
                f"delivery {number} identity {left.wire_identity} != {right.wire_identity}"
            )
        changed = [key for key, value in left.items() if value != getattr(right, key)]
        if changed:
            raise AssertionError(f"delivery {number} changed {', '.join(changed)}")


@pytest.mark.scenario("SC-TXRSP-CONCURRENT-OLD-NEW", "SC-TXRSP-WRAP-AGE")
async def test_parent_fifo_stall_invariance(txrsp_env, txrsp_model, capsys):
    history = _parent_fifo_history()
    assert len({offer.wire_identity for offer, _ in history}) == 34
    plain, reference = await _run_fifo_arm(txrsp_env, txrsp_model, history, stalled=False, capsys=capsys)

    # Both ledgers have closed. Reinitialize only the empty queue and use
    # disjoint accounting keys for the same logical offers in the next epoch.
    cancelled = txrsp_model.assert_reset()
    assert not cancelled
    reset = await txrsp_env.reset(hold_cycles=1)
    txrsp_model.release_reset()
    assert reset.released.epoch == reset.before.epoch + 1 == txrsp_model.epoch
    for edge in (reset.before, reset.asserted, reset.held[0].post, reset.released):
        assert not edge.out_valid and not edge.pipe_valid and not edge.mshr_valid
    repeated = tuple((replace(offer, uid=("stall", offer.uid)), expected)
                     for offer, expected in history)
    stalled, observed = await _run_fifo_arm(txrsp_env, txrsp_model, repeated, stalled=True, capsys=capsys)
    assert tuple(replace(offer, uid=("stall", offer.uid)) for offer in plain) == stalled
    _compare_fifo_outputs(reference, observed)

    # Mutate only a detached sequence, never the monitored edges or coverage.
    for number in (16, 32):
        swapped = list(observed)
        swapped[number-1], swapped[number] = swapped[number], swapped[number-1]
        with pytest.raises(AssertionError) as failure:
            _compare_fifo_outputs(reference, swapped)
        assert str(failure.value) == (
            f"delivery {number} identity {history[number-1][0].wire_identity} != "
            f"{history[number][0].wire_identity}"
        )
    with capsys.disabled():
        print("TXRSP paired 34x12 invariant, rejected swaps 16/17 and 32/33")


@pytest.mark.scenario("SC-TXRSP-MSHR-WAIT-NEXT")
@pytest.mark.parametrize("wait_first", [False, True], ids=["q13-immediate", "q14-two-waits"])
async def test_parent_compack_acceptance_pair(txrsp_env, txrsp_model, capsys, wait_first):
    """Compare identical grant offers with and without prior blocked edges."""
    fillers = tuple(
        _parent_compack(
            f"grant-{index}", home=0x73, grant_dbid=0x340 + index,
            associated_tags_set=index % 2 == 1,
        )
        for index in range(13)
    )
    snoop, snoop_expected = _parent_snpresp(
        "snoop-before-wait", requester=0x35, home=0x72, snoop_txn=0x535,
    )
    waiter, waiter_expected = _parent_compack(
        "waiting-grant", home=0x73, grant_dbid=0x55a, associated_tags_set=True,
    )
    prefix = fillers + (((snoop, snoop_expected),) if wait_first else ())
    history = (*prefix, (waiter, waiter_expected))
    _register_parent_history(txrsp_env, txrsp_model, history)
    writes = []
    reads = []
    for offer, _ in fillers:
        _, fill = await _edge(txrsp_env, txrsp_model, Drive(mshr=offer), expect_mshr=True)
        assert fill.pre.accepts_mshr and not fill.pre.consumes
        writes.append(fill.pre)
    waits = []
    if wait_first:
        _, fill = await _edge(txrsp_env, txrsp_model, Drive(pipe=snoop), pipe_admitted=True)
        assert fill.pre.pipe_valid and not fill.pre.consumes
        writes.append(fill.pre)
        for _ in range(2):
            _, wait = await _edge(txrsp_env, txrsp_model, Drive(mshr=waiter), expect_mshr=False)
            assert wait.completion is None and not wait.pre.out_ready
            assert wait.pre.out_valid and wait.pre.out_payload == wait.post.out_payload
            assert len(txrsp_env.pending) == len(txrsp_model.pending) == 14
            waits.append(wait.pre)
        _, pop = await _edge(txrsp_env, txrsp_model, Drive(mshr=waiter, out_ready=True),
                             expect_mshr=False)
        assert pop.pre.consumes and pop.completion.uid == fillers[0][0].uid
        assert pop.post.mshr_ready and pop.post.mshr_valid
        assert pop.post.mshr_payload == waiter.payload
        reads.append(pop.completion)
        waits.append(pop.pre)
        for edge in waits:
            assert edge.mshr_valid and edge.mshr_uid == waiter.uid and not edge.mshr_ready
            assert edge.mshr_payload == waiter.payload and not edge.pipe_valid
            assert not edge.accepts_mshr and not any(slot.valid for slot in edge.status)

    assert len(writes) - len(reads) == len(txrsp_env.pending) == len(txrsp_model.pending) == 13
    _, accept = await _edge(txrsp_env, txrsp_model, Drive(mshr=waiter), expect_mshr=True)
    assert accept.pre.accepts_mshr and not accept.pre.consumes and not accept.pre.pipe_valid
    assert accept.pre.mshr_uid == waiter.uid and accept.pre.mshr_payload == waiter.payload
    assert not any(slot.valid for slot in accept.pre.status)
    edges = [writes[-1], *waits, accept.pre]
    assert all(b.cycle == a.cycle + 1 for a, b in zip(edges, edges[1:]))
    writes.append(accept.pre)
    drain = await _finish_drain(txrsp_env, txrsp_model, 14)
    assert all(not x.pre.mshr_valid and not x.pre.pipe_valid for x in drain)
    assert all(x.pre.out_ready and not x.pre.out_valid and not x.post.out_valid for x in drain[-2:])
    reads.extend(x.completion for x in drain[:-2])
    for (offer, expected), write, read in zip(history, writes, reads, strict=True):
        assert read.uid == offer.uid and read.accepted.edge == write
        assert read.fields == expected.checked_fields
        assert expected.project(read.edge.out_payload) == expected.project(expected.response)
    assert sum(item.uid == waiter.uid for item in reads) == 1
    # Ready timing is a closure diagnostic. Credit just the handshake events.
    sampler = TxrspCoverage()
    for edge in waits:
        sampler.sample_edge(edge.coverage_snapshot(
            sampler_snapshot_type, sampler_status_type, occupancy=14), compared=_MSHR_HANDSHAKE)
    sampler.sample_edge(accept.pre.coverage_snapshot(
        sampler_snapshot_type, sampler_status_type, occupancy=13), compared=_MSHR_HANDSHAKE)
    with capsys.disabled():
        print(f"TXRSP CompAck blocked={[e.cycle for e in waits]} Q13 accept={accept.pre.cycle} "
              f"delivery={reads[-1].edge.cycle} ordered={len(reads)} quiet=2")


async def _isolated_heads(txrsp_env, model, history):
    """Capture a control word before each isolated consume, never from the replay."""
    pairs = []
    for offer, expected in history:
        assert not txrsp_env.pending and not model.pending
        control = replace(offer, uid=("isolated", offer.uid))
        _register_parent_history(txrsp_env, model, ((control, expected),))
        pipe = isinstance(control.payload, PipePayload)
        drive = Drive(pipe=control, out_ready=True) if pipe else Drive(mshr=control, out_ready=True)
        _, first = await _edge(txrsp_env, model, drive, pipe_admitted=pipe,
                               expect_mshr=None if pipe else True)
        assert (first.pre.pipe_valid, first.pre.accepts_mshr) == (pipe, not pipe)
        assert not first.pre.out_valid and first.completion is None
        assert first.post.out_valid and txrsp_env.pending == (control.uid,)
        word = first.post.out_payload
        assert {name for name, _ in word.items()} == OUTPUT_FIELDS
        assert expected.project(word) == expected.project(expected.response)
        pairs.append((offer, word))
        _, pop = await _edge(txrsp_env, model, Drive(out_ready=True))
        assert pop.pre.consumes and pop.pre.out_payload == word
        assert pop.completion.uid == control.uid and not pop.post.out_valid
        assert pop.completion.fields == expected.checked_fields < OUTPUT_FIELDS

    await _finish_drain(txrsp_env, model, 0)
    # Restore the same empty starting position for the independent replay.
    assert not model.assert_reset()
    reset = await txrsp_env.reset(hold_cycles=1)
    model.release_reset()
    assert reset.released.epoch == model.epoch == reset.before.epoch + 1
    assert not reset.before.out_valid and not reset.released.out_valid
    return tuple(pairs)


def _check_fifo_faults(pairs, trace, history):
    """Corrupt just the first appearance of a previously hidden word."""
    # status.log ordered transfers. First visibility follows the previous pop.
    for index, visible in ((13, 1256), (15, 1258), (16, 1259)):
        target = trace[visible]
        first = target.post
        offer, authority = history[index]
        assert first.out_valid and first.out_payload.wire_identity == offer.wire_identity
        assert len(authority.checked_fields) == 6 and "dbID" not in authority.checked_fields
        word = first.out_payload
        flipped = replace(word, dbID=word.dbID ^ (1 << 11))
        assert authority.project(flipped) == authority.project(word)
        faults = (
            (replace(first, out_payload=flipped), "dbID xor=0x800"),
            (replace(first, out_payload=replace(word, opcode=0x02)), "opcode xor=0x3"),
            (replace(first, out_payload=target.pre.out_payload), "wrong identity"),
            (replace(first, out_valid=False), "missing valid"),
        )
        for corrupted, reason in faults:
            replay = PairedFifo(pairs)
            for parent_cycle in range(1212, visible):
                replay.observe(trace[parent_cycle])
            with pytest.raises(AssertionError) as caught:
                replay.observe(replace(target, post=corrupted))
            assert str(caught.value) == f"post cycle={first.cycle} uid={offer.uid} {reason}"


def _sample_checked_storage(fifo, capsys):
    """Check local counts independently of the aggregate before publication."""
    probe = TxrspCoverage(capture=False)
    probe.sample_paired_fifo(fifo)
    report = probe.groups["G-TXRSP-STORAGE"].report()
    counts = {point["name"]: point["counts"] for point in report["points"]}
    long = len(fifo.reads) == 34
    assert counts["concurrent"] == {
        "1/pipe": 15 if long else 2, "1/mshr": 16 if long else 1, "15/pipe": 0,
    }
    assert counts["wrap"] == {
        f"{direction}/{n}": int(long)
        for direction in ("read", "write") for n in _WRAP_NEIGHBORS
    }
    assert not any(counts["empty_first"].values())
    assert not any(counts["full_boundary"].values())
    for name, group in probe.groups.items():
        if name != "G-TXRSP-STORAGE":
            assert group.report()["samples"] == 0
    with capsys.disabled():
        print(f"TXRSP storage closed={len(fifo.reads)} concurrent={counts['concurrent']} "
              f"wrap={counts['wrap']}")
    TxrspCoverage().sample_paired_fifo(fifo)


def _reject_storage_faults(pairs, cycles):
    """Replay isolated copies through the same checker and publication path."""
    sampler = TxrspCoverage(capture=False)
    initial = {name: group.report() for name, group in sampler.groups.items()}
    second = cycles[1]
    word = second.post.out_payload
    corrupt = replace(word, dbID=word.dbID ^ 1)
    epochs = replace(second, pre=replace(second.pre, epoch=second.pre.epoch + 1),
                     post=replace(second.post, epoch=second.post.epoch + 1))

    class MissingField(PairedFifo):
        def finish(self):
            records = super().finish()
            last = records[-1]
            return (*records[:-1], replace(last, compared_fields=last.compared_fields - {"dbID"}))

    def with_word(payload):
        changed = replace(second, post=replace(second.post, out_payload=payload))
        return [cycles[0], changed, *cycles[2:]]

    faults = (
        (MissingField, cycles, "incomplete transport comparison"),
        (PairedFifo, with_word(corrupt), "dbID xor=0x1"),
        (PairedFifo, with_word(cycles[2].post.out_payload), "wrong identity"),
        (PairedFifo, [cycles[0], epochs, *cycles[2:]], "cross-epoch FIFO history"),
        (PairedFifo, cycles[:-3], "undrained FIFO"),
        (PairedFifo, cycles[:-1], "missing quiet tail"),
    )
    for checker, trace, reason in faults:
        with pytest.raises(AssertionError, match=reason):
            replay = checker(pairs)
            for cycle in trace:
                replay.observe(cycle)
            sampler.sample_paired_fifo(replay)
        assert {name: group.report() for name, group in sampler.groups.items()} == initial


@pytest.mark.scenario("SC-TXRSP-CONCURRENT-OLD-NEW", "SC-TXRSP-WRAP-AGE")
async def test_parent_fifo_short_no_wrap(txrsp_env, txrsp_model, capsys):
    """Match four isolated controls against three Q=1 replacements and a drain."""
    history = _parent_fifo_history()[:4]
    pairs = await _isolated_heads(txrsp_env, txrsp_model, history)
    fifo = PairedFifo(pairs)
    _register_parent_history(txrsp_env, txrsp_model, history)
    cycles = []
    for offer, _ in history:
        pipe = isinstance(offer.payload, PipePayload)
        drive = Drive(pipe=offer, out_ready=True) if pipe else Drive(mshr=offer, out_ready=True)
        plan, cycle = await _edge(txrsp_env, txrsp_model, drive, pipe_admitted=pipe,
                                  expect_mshr=None if pipe else True)
        assert plan.accepted.offer == offer
        assert cycle.post.out_payload.wire_identity == offer.wire_identity
        assert cycle.pre.consumes == bool(cycles)
        fifo.observe(cycle)
        cycles.append(cycle)
    for cycle in await _finish_drain(txrsp_env, txrsp_model, 1):
        fifo.observe(cycle)
        cycles.append(cycle)
    assert (fifo.peak, fifo.overlaps, fifo.quiet) == (1, 3, 2)
    _reject_storage_faults(pairs, cycles)
    with capsys.disabled():
        print("TXRSP storage rejected missing-field bit-error order epoch undrained short-tail "
              "all group counters unchanged")
    _sample_checked_storage(fifo, capsys)



def _reject_early_tail(pairs, prefix, overlap):
    """Replace only the observed head by the incoming word on an isolated replay."""
    sampler = TxrspCoverage(capture=False)
    before = {name: group.report() for name, group in sampler.groups.items()}
    tail = pairs[-1][1]
    for phase, index in (("pre", 0), ("post", 1)):
        replay = PairedFifo(pairs)
        for cycle in prefix:
            replay.observe(cycle)
        edge = getattr(overlap, phase)
        changed = replace(overlap, **{phase: replace(edge, out_payload=tail)})
        with pytest.raises(AssertionError) as caught:
            replay.observe(changed)
            sampler.sample_paired_fifo(replay)
        uid = pairs[index][0].uid
        assert str(caught.value) == f"{phase} cycle={edge.cycle} uid={uid} wrong identity"
        assert {name: group.report() for name, group in sampler.groups.items()} == before


@pytest.mark.scenario("SC-TXRSP-CONCURRENT-OLD-NEW")
async def test_leaf_snpresp_q15_concurrent_pipe(txrsp_env, txrsp_model, capsys):
    """Change only receiver timing at the sixteenth offer, then drain at the leaf."""
    original, pair, single = _slice_snoop_offers()
    history = original[:16]
    uids = tuple(o.uid for o, _ in history)
    pairs = await _isolated_heads(txrsp_env, txrsp_model, history)
    fifo = PairedFifo(pairs)
    _register_parent_history(txrsp_env, txrsp_model, history)

    prefix = []
    for index, (offer, _) in enumerate(history):
        assert txrsp_env.pending == uids[:index] == tuple(e.offer.uid for e in txrsp_model.pending)
        # status.log:47-48 retains channel 010 even on the first invalid slot.
        simultaneous = index == 15
        status = single if simultaneous else pair
        drive = Drive(pipe=offer, status=status, out_ready=simultaneous)
        plan, cycle = await _edge(txrsp_env, txrsp_model, drive, pressure=True, pipe_admitted=True)
        fifo.observe(cycle)
        pre = cycle.pre
        assert pre.normal_edge and pre.pipe_valid and not pre.mshr_valid
        assert pre.status == status and pre.out_ready == pre.consumes == simultaneous
        assert pre.pipe_uid == offer.uid and pre.pipe_payload == offer.payload
        assert plan.accepted.offer == offer
        if not simultaneous:
            assert cycle.completion is None and txrsp_env.pending == uids[:index + 1]
            prefix.append(cycle)

    overlap = cycle
    assert len(prefix) == 15 and pre.block_mshr and pre.block_sink_b
    assert pre.pipe_payload.txnID == 0x50f and pre.out_payload.txnID == 0x500
    assert overlap.completion.uid == plan.due.offer.uid == uids[0]
    assert overlap.post.out_valid and overlap.post.out_payload.txnID == 0x501
    assert txrsp_env.pending == uids[1:] == tuple(e.offer.uid for e in txrsp_model.pending)
    assert fifo.reads == [(uids[0], pre.cycle)] and fifo.writes[-1] == (uids[-1], pre.cycle)

    drain = await _finish_drain(txrsp_env, txrsp_model, 15)
    for item in drain:
        assert item.pre.out_ready and not item.pre.pipe_valid and not item.pre.mshr_valid
        fifo.observe(item)
    receipts = fifo.finish()
    assert tuple(r.completion.uid for r in receipts) == uids
    assert receipts[0].consume_q == receipts[-1].offer_q == 15
    assert receipts[0].completion.edge == receipts[-1].completion.accepted.edge == pre
    assert receipts[-1].completion.edge.cycle == pre.cycle + 15
    assert all(r.compared_fields == OUTPUT_FIELDS and len(r.completion.fields) == 6
               for r in receipts)
    assert (fifo.peak, fifo.overlaps, fifo.quiet) == (15, 1, 2)
    _reject_early_tail(pairs, prefix, overlap)

    probe = TxrspCoverage(capture=False)
    probe.sample_paired_fifo(fifo)
    storage = probe.groups["G-TXRSP-STORAGE"].report()
    counts = {p["name"]: p["counts"] for p in storage["points"]}
    assert storage["samples"] == 1
    assert counts["concurrent"] == {"1/pipe": 0, "1/mshr": 0, "15/pipe": 1}
    assert all(group.report()["samples"] == 0 for name, group in probe.groups.items()
               if name != "G-TXRSP-STORAGE")
    with capsys.disabled():
        print(f"TXRSP leaf 1227 ready={int(pre.out_ready)} Q={receipts[0].consume_q} "
              f"pop={pre.out_payload.txnID:#x} append={pre.pipe_payload.txnID:#x} "
              f"post_head={overlap.post.out_payload.txnID:#x} deliveries={len(receipts)} "
              f"quiet={fifo.quiet} rejected=early-tail-pre/post concurrent={counts['concurrent']}")
    TxrspCoverage().sample_paired_fifo(fifo)


async def _settle_tagged_response(txrsp_env, model, transaction):
    """One capacity-qualified write, its unique next-edge pop and two idle edges."""
    offer, oracle = transaction
    assert not txrsp_env.pending and not model.pending
    _register_parent_history(txrsp_env, model, (transaction,))
    plan, write = await _edge(txrsp_env, model, Drive(pipe=offer, out_ready=True),
                              pipe_admitted=True)
    assert plan.accepted.offer == offer and plan.accepted.epoch == model.epoch
    assert write.pre.pipe_valid and write.pre.pipe_payload == offer.payload
    assert write.pre.pipe_uid == offer.uid and not write.pre.mshr_valid
    assert write.pre.out_ready and not write.pre.out_valid and not write.pre.consumes
    assert write.completion is None and write.post.out_valid
    assert txrsp_env.pending == (offer.uid,) and model.pending == (plan.accepted,)
    word = write.post.out_payload
    assert word.wire_identity == offer.wire_identity
    assert oracle.project(word) == oracle.project(oracle.response)
    pop, *quiet = await _finish_drain(txrsp_env, model, 1)
    assert pop.pre.consumes and pop.pre.out_payload == word and not pop.post.out_valid
    assert pop.completion.uid == offer.uid and pop.completion.accepted.edge == write.pre
    assert pop.completion.fields == oracle.checked_fields < OUTPUT_FIELDS
    assert all(not item.pre.out_valid and item.completion is None for item in quiet)
    for offset, item in enumerate((pop, *quiet), 1):
        assert item.pre.cycle == write.pre.cycle + offset
        assert item.pre.normal_edge and item.pre.out_ready and not item.post.out_valid
        assert not item.pre.pipe_valid and not item.pre.mshr_valid
        assert item.pre.epoch == item.post.epoch == write.pre.epoch == model.epoch
    return (write, pop, *quiet)


async def _recovery_idle(txrsp_env, model, ready):
    _, item = await _edge(txrsp_env, model, Drive(out_ready=ready))
    assert item.pre.normal_edge and item.pre.out_ready is ready and item.completion is None
    for edge in (item.pre, item.post):
        assert edge.epoch == model.epoch and not edge.reset
        assert not edge.pipe_valid and not edge.mshr_valid and not edge.out_valid
        assert not edge.accepts_mshr and not edge.consumes
    assert not txrsp_env.pending and not model.pending
    return item


def _reset_snapshot(edge, occupancy=0):
    return edge.coverage_snapshot(sampler_snapshot_type, sampler_status_type,
                                  occupancy=occupancy)


def _compare_fresh_delivery(released, pair, trace):
    """Check the entire post-release transport before either reset case samples."""
    assert trace[0].pre.cycle == released.cycle + 1
    assert trace[0].pre.epoch == released.epoch, "wrong release epoch"
    fifo = PairedFifo((pair,))
    for item in trace:
        fifo.observe(item)
    receipt, = fifo.finish()
    done = receipt.completion
    assert (receipt.offer_q, receipt.consume_q) == (0, 1)
    assert receipt.write_number == receipt.read_number == 1
    assert done.accepted.edge == trace[2].pre and done.edge == trace[3].pre
    assert done.fields < receipt.compared_fields == OUTPUT_FIELDS
    assert fifo.quiet == 2

    compared = frozenset({"CP-TXRSP-RESET-LOGICAL"})
    delivery = _cov["Delivery"](
        _reset_snapshot(done.edge, receipt.consume_q), _reset_snapshot(done.accepted.edge, receipt.offer_q),
        done.uid, compared, receipt.compared_fields, receipt.write_number, receipt.read_number,
    )
    assert delivery.matched and delivery.source == "pipe"
    return delivery


def _check_recovery(sampler, reset, pair, trace):
    """Qualify only the empty-epoch recovery invariant against the locked control."""
    before, released = reset.before, reset.released
    assert released.epoch == before.epoch + 1 and not before.out_valid
    delivery = _compare_fresh_delivery(released, pair, trace)
    sampler.sample_reset_drain(
        _reset_snapshot(before), _reset_snapshot(released), (pair[0].uid,), (delivery,),
        tuple(_reset_snapshot(item.pre) for item in trace[-2:]), compared=delivery.compared,
    )
    return delivery


def _reject_recovery_faults(reset, pair, trace, old_word):
    probe = TxrspCoverage(capture=False)
    initial = {name: group.report() for name, group in probe.groups.items()}
    write = trace[2]
    word = write.post.out_payload

    def substitute(payload):
        changed = replace(write, post=replace(write.post, out_payload=payload))
        return (*trace[:2], changed, *trace[3:])

    wrong_epoch = replace(write, pre=replace(write.pre, epoch=reset.before.epoch),
                          post=replace(write.post, epoch=reset.before.epoch))
    for fault, reason in (
        (substitute(old_word), "wrong identity"),
        (substitute(replace(word, dbID=word.dbID ^ 1)), "dbID xor=0x1"),
        ((*trace[:2], wrong_epoch, *trace[3:]), "cross-epoch FIFO history"),
        (trace[:-1], "missing quiet tail"),
    ):
        with pytest.raises(AssertionError, match=reason):
            _check_recovery(probe, reset, pair, fault)
        assert {name: group.report() for name, group in probe.groups.items()} == initial


@pytest.mark.scenario("SC-TXRSP-RESET-ASYNC-EPOCH")
async def test_paired_drained_reset_recovery(txrsp_env, txrsp_model, capsys):
    """Repeat an authored old/new pair with a quiet reset replacing one idle edge."""
    model = txrsp_model
    old, old_oracle = _parent_snpresp(
        "reset-old", requester=0x35, home=0x72, snoop_txn=0x500)
    fresh, oracle = _parent_snpresp(
        "reset-new", requester=0x36, home=0x72, snoop_txn=0x501)
    assert old.wire_identity != fresh.wire_identity

    # Lock both first-head words before the reset arm. The two arms have
    # identical source payloads and different ledger keys throughout.
    epoch = model.epoch
    baseline = await _settle_tagged_response(txrsp_env, model, (replace(old, uid="control-old"),
                                                        old_oracle))
    for ready in (False, False, True):
        await _recovery_idle(txrsp_env, model, ready)
    reference = await _settle_tagged_response(txrsp_env, model, (replace(fresh, uid="control-new"),
                                                         oracle))
    assert reference[0].pre.cycle == baseline[-1].post.cycle + 4
    assert model.epoch == epoch
    pair = (fresh, reference[0].post.out_payload)

    # Align the empty starting state. Both resets require already-closed ledgers.
    assert model.assert_reset() == ()
    start = await txrsp_env.reset(hold_cycles=1)
    model.release_reset()
    assert start.released.epoch == model.epoch == epoch + 1
    assert not start.before.out_valid and not start.released.out_valid
    settled = await _settle_tagged_response(txrsp_env, model, (old, old_oracle))
    old_word = settled[0].post.out_payload
    assert old_word == baseline[0].post.out_payload
    assert model.assert_reset() == ()
    reset = await txrsp_env.reset(hold_cycles=1)
    model.release_reset()
    assert reset.before.cycle == settled[-1].post.cycle
    assert reset.before.native_tick == settled[-1].post.native_tick
    _check_empty_reset(txrsp_env, model, reset, settled[1].pre.epoch,
                       TxrspCoverage(capture=False), capsys, history="paired-drained")

    idle = [await _recovery_idle(txrsp_env, model, ready) for ready in (False, True)]
    assert idle[0].pre.native_tick == reset.released.native_tick
    recovered = await _settle_tagged_response(txrsp_env, model, (fresh, oracle))
    trace = (*idle, *recovered)
    _reject_recovery_faults(reset, pair, trace, old_word)
    sampler = TxrspCoverage()
    delivery = _check_recovery(sampler, reset, pair, trace)
    report = sampler.groups["G-TXRSP-RESET"].report()
    assert report["samples"] == report["points"][0]["counts"]["empty/new_epoch"] == 1
    with capsys.disabled():
        print(f"TXRSP paired recovery control={baseline[1].completion.uid}/"
              f"{reference[1].completion.uid} epoch={epoch} "
              f"old={old.uid}/{old.wire_identity}@{settled[1].pre.cycle} "
              f"reset={reset.before.epoch}->{reset.released.epoch} "
              f"release={reset.released.cycle} idle=0,1 new={delivery.uid}/{fresh.wire_identity} "
              f"write={delivery.offer.cycle} pop={delivery.edge.cycle} "
              f"protocol={len(oracle.checked_fields)} transport={len(delivery.fields)} "
              "quiet=2 rejected=stale,dbID,epoch,tail empty/new_epoch=1")


async def _pending_prefix(txrsp_env, model, offer, oracle):
    """Admit one tagged response and hold its checked head through one idle edge."""
    assert not txrsp_env.pending and not model.pending and not model.outstanding
    _register_parent_history(txrsp_env, model, ((offer, oracle),))
    plan, write = await _edge(txrsp_env, model, Drive(pipe=offer), pipe_admitted=True)
    assert plan.accepted.offer == offer and plan.accepted.epoch == model.epoch
    assert write.pre.pipe_valid and write.pre.pipe_uid == offer.uid
    assert write.pre.pipe_payload == offer.payload and not write.pre.mshr_valid
    assert not write.pre.out_ready and not write.pre.out_valid and write.completion is None
    _, stall = await _edge(txrsp_env, model)
    assert stall.completion is None and stall.pre.cycle == write.pre.cycle + 1
    assert not stall.pre.pipe_valid and not stall.pre.mshr_valid
    word = write.post.out_payload
    assert word.wire_identity == offer.wire_identity
    assert oracle.project(word) == oracle.project(oracle.response)
    for edge in (write.post, stall.pre, stall.post):
        assert edge.out_valid and not edge.out_ready and not edge.consumes
        assert edge.out_payload == word and edge.epoch == model.epoch
    assert txrsp_env.pending == (offer.uid,) and model.pending == (plan.accepted,)
    return stall.post


def _check_pending_recovery(sampler, frozen, last, reset, pair, trace):
    """Keep the old leaf obligation separate from the new epoch's receipts."""
    old, = frozen
    before, asserted, released = reset.before, reset.asserted, reset.released
    held, = reset.held
    assert before.phase == "before" and not before.reset and before.out_valid
    assert before.epoch == last.epoch == old.epoch
    assert before.out_payload == last.out_payload
    assert before.out_payload.wire_identity == old.offer.wire_identity
    assert old.offer.uid != pair[0].uid and old.offer.wire_identity != pair[0].wire_identity
    assert last.native_tick == before.native_tick == asserted.native_tick == held.pre.native_tick
    assert last.cycle == before.cycle == asserted.cycle
    assert asserted.phase == "asserted" and asserted.reset
    assert not asserted.out_valid, "delayed clear"
    assert held.pre.phase == "pre" and held.post.phase == "post"
    assert held.pre.reset and held.post.reset and held.completion is None
    assert held.pre.native_tick < held.post.native_tick == released.native_tick
    assert held.pre.cycle == held.post.cycle == released.cycle == before.cycle + 1
    assert released.phase == "released" and not released.reset
    for edge in (before, asserted, held.pre, held.post, released):
        assert not edge.pipe_valid and not edge.mshr_valid and not edge.out_ready
        assert not edge.accepts_mshr and not edge.consumes
    for edge in (asserted, held.pre, held.post, released):
        assert edge.epoch == before.epoch + 1, "wrong reset epoch"
        assert not edge.out_valid, "old head returned"
    assert trace[0].pre.native_tick == released.native_tick
    delivery = _compare_fresh_delivery(released, pair, trace)
    assert delivery.uid == pair[0].uid and delivery.uid != old.offer.uid

    # Only the semantic label changes on the checked held post-edge observation.
    start = _reset_snapshot(before, len(frozen))
    end = _reset_snapshot(released)
    for sample in (_reset_snapshot(asserted), replace(_reset_snapshot(held.post), phase="held"), end):
        sampler.sample_reset_phase(start, sample, compared=delivery.compared)
    sampler.sample_reset_drain(
        start, end, (pair[0].uid,), (delivery,),
        tuple(_reset_snapshot(item.pre) for item in trace[-2:]), compared=delivery.compared,
    )
    return delivery


def _reject_pending_faults(frozen, last, reset, pair, trace):
    probe = TxrspCoverage(capture=False)
    initial = {name: group.report() for name, group in probe.groups.items()}
    stale = last.out_payload
    delay = replace(reset.asserted, out_valid=True, out_payload=stale)
    replay = replace(reset.released, out_valid=True, out_payload=stale)
    wrong = replace(reset.released, epoch=reset.before.epoch)
    bad_head = replace(trace[2], post=replace(trace[2].post, out_payload=stale))
    for fault, history, reason in (
        (replace(reset, asserted=delay), trace, "delayed clear"),
        (replace(reset, released=replay), trace, "old head returned"),
        (replace(reset, released=wrong), trace, "wrong reset epoch"),
        (reset, (*trace[:2], bad_head, *trace[3:]), "wrong identity"),
        (reset, trace[:-1], "missing quiet tail"),
    ):
        with pytest.raises(AssertionError, match=reason):
            _check_pending_recovery(probe, frozen, last, fault, pair, history)
        assert {name: group.report() for name, group in probe.groups.items()} == initial


@pytest.mark.scenario("SC-TXRSP-RESET-ASYNC-EPOCH")
async def test_paired_pending_reset_recovery(txrsp_env, txrsp_model, capsys):
    """Compare a held Q1 head with and without an isolated asynchronous reset."""
    model = txrsp_model
    old, old_oracle = _parent_snpresp("q1-old", requester=0x35, home=0x72, snoop_txn=0x500)
    fresh, oracle = _parent_snpresp("q1-new", requester=0x36, home=0x72, snoop_txn=0x501)
    control = replace(old, uid="q1-control-old")
    head = await _pending_prefix(txrsp_env, model, control, old_oracle)
    _, held = await _edge(txrsp_env, model)
    assert held.completion is None and not held.pre.pipe_valid and not held.pre.mshr_valid
    for edge in (held.pre, held.post):
        assert edge.out_valid and not edge.out_ready and edge.out_payload == head.out_payload
    pop, *quiet = await _finish_drain(txrsp_env, model, 1)
    assert pop.completion.uid == control.uid and pop.pre.out_payload == head.out_payload
    assert pop.pre.consumes and not pop.post.out_valid and pop.pre.epoch == head.epoch
    assert all(item.pre.out_ready and not item.pre.out_valid for item in quiet)
    reference = await _settle_tagged_response(txrsp_env, model, (replace(fresh, uid="q1-control-new"),
                                                         oracle))
    assert reference[1].pre.epoch == head.epoch
    pair = (fresh, reference[0].post.out_payload)

    # Align the second arm at empty. Only the second reset interrupts a held UID.
    assert model.assert_reset() == ()
    start = await txrsp_env.reset(hold_cycles=1)
    model.release_reset()
    assert start.released.epoch == model.epoch and not start.released.out_valid
    last = await _pending_prefix(txrsp_env, model, old, old_oracle)
    assert last.out_payload == head.out_payload
    frozen = model.pending
    assert len(frozen) == 1 and frozen[0].offer == old and not model.outstanding
    # cancel=True retires local prediction/checker state only. Keep the immutable
    # entry for the separate leaf isolation ledger throughout the new epoch.
    assert model.assert_reset(cancel=True) == frozen
    reset = await txrsp_env.reset(cancel=True, hold_cycles=1)
    model.release_reset()
    assert not model.pending and not txrsp_env.pending and reset.released.epoch == model.epoch
    idle = [await _recovery_idle(txrsp_env, model, ready) for ready in (False, True)]
    recovered = await _settle_tagged_response(txrsp_env, model, (fresh, oracle))
    trace = (*idle, *recovered)
    assert tuple(item.completion.uid for item in trace if item.completion) == (fresh.uid,)
    _reject_pending_faults(frozen, last, reset, pair, trace)
    sampler = TxrspCoverage()
    done = _check_pending_recovery(sampler, frozen, last, reset, pair, trace)
    report = sampler.groups["G-TXRSP-RESET"].report()
    counts = report["points"][0]["counts"]
    assert report["samples"] == 4
    assert all(counts[f"pending/{phase}"] == 1 for phase in ("async", "held", "released", "new_epoch"))
    with capsys.disabled():
        print(f"TXRSP Q1 control={pop.completion.uid}/{reference[1].completion.uid} "
              f"frozen={frozen[0].identity}/{old.wire_identity} Q={len(frozen)} "
              f"ticks={last.native_tick}/{reset.asserted.native_tick}/"
              f"{reset.held[0].post.native_tick}/{reset.released.native_tick} "
              f"valid={int(last.out_valid)}/{int(reset.asserted.out_valid)}/"
              f"{int(reset.held[0].post.out_valid)}/{int(reset.released.out_valid)} "
              f"epoch={last.epoch}->{model.epoch} new={done.uid}/{fresh.wire_identity} "
              f"write={done.offer.cycle} pop={done.edge.cycle} quiet=2 "
              f"protocol={len(oracle.checked_fields)} transport={len(done.fields)} "
              "rejected=delay,replay,epoch,stale-head,tail pending=1/1/1/1")


def _reject_reused_word(pairs, history, writes, corrupted, reason):
    """Replay only monitored observations. Neither negative control samples coverage."""
    transport = PairedFifo(pairs)
    protocol = TxrspChecker()
    for offer, expected in history:
        protocol.expect(offer, expected)
    for cycle in writes[:-1]:
        transport.observe(cycle)
        protocol.observe(cycle.pre, pipe_admitted=cycle.pre.pipe_valid,
                         expect_mshr=True if cycle.pre.mshr_valid else None)
        protocol.check_head(cycle.post)
    last = writes[-1]
    protocol.observe(last.pre, expect_mshr=True)
    uid = history[-1][0].uid
    fault = replace(last.post, out_payload=corrupted)
    with pytest.raises(AssertionError, match=rf"{uid}.*{reason}"):
        transport.observe(replace(last, post=fault))
    semantic_error = "wrong identity" if reason == "wrong identity" else "wrong fields opcode"
    with pytest.raises(AssertionError, match=rf"{uid}.*{semantic_error}"):
        protocol.check_head(fault)


async def _reuse_arm(txrsp_env, model, history, capsys):
    # Capture the target first, in isolation, before presenting this arm's
    # predecessor. _isolated_heads drains and resets before the measured arm.
    isolated = await _isolated_heads(txrsp_env, model, history[-1:] + history[:-1])
    pairs = isolated[1:] + isolated[:1]
    fifo = PairedFifo(pairs)
    _register_parent_history(txrsp_env, model, history)
    writes = []
    for offer, _ in history:
        pipe = isinstance(offer.payload, PipePayload)
        drive = Drive(pipe=offer, out_ready=True) if pipe else Drive(mshr=offer, out_ready=True)
        plan, cycle = await _edge(txrsp_env, model, drive, pipe_admitted=pipe,
                                  expect_mshr=None if pipe else True)
        assert plan.accepted.offer == offer
        assert (cycle.pre.pipe_valid, cycle.pre.accepts_mshr) == (pipe, not pipe)
        assert cycle.pre.out_ready and cycle.pre.consumes == bool(writes)
        fifo.observe(cycle)
        writes.append(cycle)

    target, oracle = history[-1]
    assert writes[-1].pre.accepts_mshr and writes[-1].post.out_valid
    word = writes[-1].post.out_payload
    assert oracle.checked_fields == {
        "tgtID", "txnID", "opcode", "traceTag", "respErr", "resp", "fwdState", "pCrdType", "tagOp",
    }
    assert oracle.project(word) == oracle.project(oracle.response)
    for _ in range(2):
        _, held = await _edge(txrsp_env, model)
        assert not held.pre.out_ready and not held.pre.pipe_valid and not held.pre.mshr_valid
        assert held.pre.out_payload == held.post.out_payload == word
        fifo.observe(held)
    for cycle in await _finish_drain(txrsp_env, model, 1):
        fifo.observe(cycle)
    receipts = fifo.finish()
    assert (len(receipts), fifo.peak, fifo.overlaps, fifo.stalls, fifo.quiet) == (17, 1, 16, 2, 2)
    for n, receipt in enumerate(receipts, 1):
        assert receipt.write_number == receipt.read_number == n
        assert receipt.compared_fields == OUTPUT_FIELDS
        assert receipt.completion.edge.epoch == model.epoch
    first, last = receipts[0], receipts[-1]
    assert last.write_number - first.write_number == last.read_number - first.read_number == 16
    assert last.completion.fields == oracle.checked_fields
    assert last.completion.uid == target.uid and last.completion.edge.out_payload == word
    assert last.completion.edge.cycle == writes[-1].pre.cycle + 3
    old = first.completion.edge.out_payload
    assert old.wire_identity != word.wire_identity
    _reject_reused_word(pairs, history, writes, old, "wrong identity")
    if first.completion.accepted.source == "pipe":
        # Leave the correct new identity in place and leak only the old low opcode bit.
        assert old.opcode == 1 and word.opcode == 2
        _reject_reused_word(pairs, history, writes, replace(word, opcode=word.opcode | 1),
                            "opcode xor=0x1")
    with capsys.disabled():
        print(f"TXRSP reuse epoch={model.epoch} old={old.wire_identity}/{old.opcode} "
              f"target={target.uid}/{word.wire_identity} writes={fifo.writes[0], fifo.writes[-1]} "
              f"reads={fifo.reads[0], fifo.reads[-1]} ordinal=1->17 peak=1 hold=2 quiet=2 "
              f"protocol={len(last.completion.fields)} relative={len(last.compared_fields)} "
              f"old5={(old.respErr, old.resp, old.fwdState, old.dbID, old.pCrdType)}")
    return tuple(r.completion.edge.out_payload for r in receipts)


@pytest.mark.scenario("SC-TXRSP-MSHR-FIELDS")
async def test_tagged_compack_after_cross_source_slot_reuse(txrsp_env, txrsp_model, capsys):
    """Change only the first word of a depth-16 history, never filling the FIFO."""
    snoops, _, _ = _slice_snoop_offers()
    old_ack = _parent_compack("prior", home=0x73, grant_dbid=0x341, associated_tags_set=True)
    fresh = _parent_compack("fresh", home=0x73, grant_dbid=0x340, associated_tags_set=True)
    suffix = snoops[1:16] + (fresh,)
    arms = []
    for label, first in (("pipe", snoops[0]), ("ack", old_ack)):
        history = tuple((replace(offer, uid=f"reuse-{label}-{n}"), expected)
                        for n, (offer, expected) in enumerate((first,) + suffix, 1))
        arms.append(await _reuse_arm(txrsp_env, txrsp_model, history, capsys))
    pipe, ack = arms
    assert pipe[0].tgtID != ack[0].tgtID and pipe[0].opcode != ack[0].opcode
    assert ack[0].txnID ^ ack[-1].txnID == 1
    assert pipe[0].txnID != pipe[-1].txnID
    _compare_fifo_outputs(pipe[1:], ack[1:])
    with capsys.disabled():
        print("TXRSP reuse equal words 2..17, rejected both stale identities and Pipe opcode bit")


def _completed_read_ack(home, dbid, *, grant_seen, data_complete, tags):
    """Restrict this positive control to a fully tagged completed read."""
    if not (grant_seen and data_complete and tags and all(tags)):
        raise ValueError("requires completed tagged grant/data")
    return _parent_compack("read-ack", home=home, grant_dbid=dbid, associated_tags_set=all(tags))


def _tagged_leaf_history():
    """Project the two qualified producers independently at the leaf cut."""
    # Slice status.log:47-48, SnpOnce on the uncached invalid line.
    snoops, _, single = _slice_snoop_offers()
    snoop = snoops[15]
    # Pinned MSHR.scala:276-281,341-351. Model a completed read grant,
    # including its required data, before offering the direct response.
    # The source contract supplies eligibility. No parent simultaneity claim.
    for seen, complete, tags in ((False, True, (1, 1)), (True, False, (1,)), (True, True, (1, 0))):
        with pytest.raises(ValueError, match="requires completed tagged grant/data"):
            _completed_read_ack(0x73, 0x340, grant_seen=seen, data_complete=complete, tags=tags)
    grant = _completed_read_ack(0x73, 0x340, grant_seen=True, data_complete=True, tags=(1, 1))
    assert snoop[0].wire_identity == (0x35, 0x50f)
    assert grant[0].wire_identity == (0x73, 0x340)
    assert snoop[0].payload.chiOpcode == 1 and grant[0].payload.opcode == 2
    assert snoop[0].payload.traceTag == grant[0].payload.traceTag == 1
    assert snoop[1].checked_fields == _RSP_IDENTITY | {"resp", "respErr", "traceTag"}
    assert grant[1].checked_fields == snoop[1].checked_fields | {"fwdState", "pCrdType", "tagOp"}
    return snoop, grant, single


def _check_leaf_trace(pairs, trace):
    fifo = PairedFifo(pairs)
    for cycle in trace:
        fifo.observe(cycle)
    return fifo.finish()


def _reject_leaf_faults(pairs, trace, index):
    """Substitute the other UID or leak one arbitrary bit on the observed head."""
    edge = trace[index].pre
    assert edge.out_valid
    other = next(word for _, word in pairs if word.wire_identity != edge.out_payload.wire_identity)
    corrupt = replace(edge.out_payload, dbID=edge.out_payload.dbID ^ 1)
    for payload, reason in ((other, "wrong identity"), (corrupt, "dbID xor=0x1")):
        damaged = replace(trace[index], pre=replace(edge, out_payload=payload))
        with pytest.raises(AssertionError, match=reason):
            _check_leaf_trace(pairs, [*trace[:index], damaged, *trace[index + 1:]])


def _sample_leaf_trace(sampler, trace, receipts, shape):
    """Use the paired fields only for queue comparisons after full settlement."""
    empty = shape.startswith("empty")
    held = shape == "hold"
    invalid = frozenset({"CP-TXRSP-INVALID"})
    consume = frozenset({"CP-TXRSP-CONSUME"})
    first = frozenset({"CP-TXRSP-EMPTY"})
    windows = {0: "initial", 1: "initial", 4: "drained", 5: "drained",
               8: "drained", 9: "drained"} if empty else {}
    deliveries = []
    for receipt in receipts:
        done = receipt.completion
        assert done.fields < receipt.compared_fields == OUTPUT_FIELDS
        deliveries.append(_cov["Delivery"](
            _reset_snapshot(done.edge, receipt.consume_q),
            _reset_snapshot(done.accepted.edge, receipt.offer_q),
            done.uid, first | invalid if empty else consume if held else frozenset(),
            receipt.compared_fields, receipt.write_number, receipt.read_number,
        ))
    pre = []
    q = 0
    for i, item in enumerate(trace):
        sample = _reset_snapshot(item.pre, q)
        pre.append(sample)
        history = windows.get(i)
        if history:
            assert q == 0 and not sample.out_valid and sample.sources == "none"
        sampler.sample_edge(sample, empty_history=history,
                            compared=invalid if history else consume if held else frozenset(),
                            fields=OUTPUT_FIELDS if sample.out_valid else frozenset())
        q += int(sample.pipe_valid or sample.accepts_mshr) - int(sample.pop)
    assert q == 0
    old, new = deliveries
    if empty:
        for delivery, i, history in ((old, 2, "initial"), (new, 6, "drained")):
            assert delivery.offer == pre[i] and delivery.edge == pre[i + 1]
            assert not pre[i].out_valid and pre[i].out_ready and trace[i].post.out_valid
            sampler.sample_first_head(pre[i], _reset_snapshot(trace[i].post, 1),
                                      delivery.uid, compared=first, fields=delivery.fields,
                                      empty_history=history)
            sampler.sample_consumption(delivery, after_invalid=pre[i - 1], empty_history=history)
    elif held:
        assert new.offer == pre[3] and old.edge == pre[4] and new.edge == pre[5]
        sampler.sample_consumption(old)
        sampler.sample_consumption(new, hold_fields=old.fields)
        sampler.sample_drain((pre[0].pipe_uid, pre[3].mshr_uid), deliveries, pre[-2:], compared=consume)
    else:
        assert old.edge == new.offer == pre[1] and new.edge == pre[2]
        sampler.sample_consumption(replace(new, compared=frozenset({"CP-TXRSP-CONCURRENT"})),
                                   old_head=old)


async def _run_tagged_leaf_transport(txrsp_env, txrsp_model, shape, snoop, grant, single):
    """Compare isolated controls with ordered two-source histories at Q<=2."""
    history = (grant, snoop) if shape == "empty-mshr" else (snoop, grant)
    pairs = await _isolated_heads(txrsp_env, txrsp_model, history)
    _register_parent_history(txrsp_env, txrsp_model, history)
    pipe, ack = snoop[0], grant[0]
    idle, ready = Drive(), Drive(out_ready=True)
    if shape.startswith("empty"):
        writes = (Drive(pipe=pipe, status=single, out_ready=True),
                  Drive(mshr=ack, out_ready=True))
        a, b = writes if shape == "empty-pipe" else writes[::-1]
        prefix = (idle, ready, a, ready, idle, ready, b)
    elif shape == "hold":
        prefix = (Drive(pipe=pipe, status=single), idle, idle, Drive(mshr=ack))
    else:
        prefix = (Drive(pipe=pipe, status=single), Drive(mshr=ack, out_ready=True))

    trace = []
    for drive in prefix:
        plan, item = await _edge(txrsp_env, txrsp_model, drive, pressure=drive.pipe is not None,
                                 pipe_admitted=drive.pipe is not None,
                                 expect_mshr=True if drive.mshr else None)
        trace.append(item)
        assert item.pre.status == drive.status and item.pre.out_ready == drive.out_ready
        assert item.pre.pipe_valid == (drive.pipe is not None)
        assert item.pre.mshr_valid == item.pre.accepts_mshr == (drive.mshr is not None)
        if drive.pipe or drive.mshr:
            assert plan.accepted.offer == (drive.pipe or drive.mshr)
        if shape == "hold" and len(trace) > 1:
            assert not item.pre.consumes and item.completion is None
            assert item.pre.out_payload == item.post.out_payload == pairs[0][1]
    if shape == "overlap":
        assert item.pre.consumes and item.mshr_accepted and item.completion.uid == pipe.uid
        assert item.pre.out_payload == pairs[0][1] and item.post.out_payload == pairs[1][1]
        assert txrsp_env.pending == (ack.uid,)
    if shape == "hold":
        pending_uids = tuple(entry.offer.uid for entry in txrsp_model.pending)
        assert txrsp_env.pending == pending_uids == (pipe.uid, ack.uid)
    trace.extend(await _finish_drain(txrsp_env, txrsp_model, 2 if shape == "hold" else 1))
    receipts = _check_leaf_trace(pairs, trace)
    for (offer, oracle), receipt in zip(history, receipts, strict=True):
        done = receipt.completion
        assert done.uid == offer.uid and done.fields == oracle.checked_fields
        assert oracle.project(done.edge.out_payload) == oracle.project(oracle.response)
    assert all(not c.pre.out_valid and not c.post.out_valid and c.pre.out_ready
               and not c.pre.pipe_valid and not c.pre.mshr_valid for c in trace[-2:])
    return pairs, trace, receipts


_EMPTY_MARK = pytest.mark.scenario("SC-TXRSP-EMPTY-FIRST", "SC-TXRSP-INVALID-LEAF")


@pytest.mark.parametrize("shape", [
    pytest.param("empty-pipe", marks=_EMPTY_MARK),
    pytest.param("empty-mshr", marks=_EMPTY_MARK),
    pytest.param("hold", marks=pytest.mark.scenario("SC-TXRSP-DELIVERY-HOLD-DRAIN")),
    pytest.param("overlap", marks=pytest.mark.scenario("SC-TXRSP-CONCURRENT-OLD-NEW")),
])
async def test_tagged_leaf_transport(txrsp_env, txrsp_model, capsys, shape):
    """Compare isolated controls with ordered two-source histories at Q<=2."""
    snoop, grant, single = _tagged_leaf_history()
    pairs, trace, receipts = await _run_tagged_leaf_transport(
        txrsp_env, txrsp_model, shape, snoop, grant, single)
    sampler = TxrspCoverage()
    initial = {name: g.report()["samples"] for name, g in sampler.groups.items()}
    for index in ((3, 7) if shape.startswith("empty") else (3, 5) if shape == "hold" else (1, 2)):
        _reject_leaf_faults(pairs, trace, index)
    assert initial == {name: g.report()["samples"] for name, g in sampler.groups.items()}
    _sample_leaf_trace(sampler, trace, receipts, shape)
    counts = {n: g.report()["samples"] for n, g in sampler.groups.items() if g.report()["samples"]}
    assert "G-TXRSP-PAYLOAD" not in counts
    with capsys.disabled():
        ledger = [(r.completion.uid, r.completion.accepted.edge.cycle, r.completion.edge.cycle,
                   len(r.completion.fields), len(r.compared_fields)) for r in receipts]
        print(f"TXRSP tagged {shape} uid/write/read/CHI/relative={ledger} "
              f"quiet=2 rejected=identity,dbID x2 before sampling counts={counts}")


@pytest.mark.scenario("SC-TXRSP-DELIVERY-HOLD-DRAIN")
async def test_tagged_same_txnid_distinct_home_hold(txrsp_env, txrsp_model, capsys):
    """Check same-number identities with a controlled completed-read projection."""
    snoop, _, single = _tagged_leaf_history()
    # chi-distinct-home-20261216/review.md supplies the controlled read:
    # two tagged CompData beats with matching HomeNID and DBID. TXRSP
    # receives the resulting offer, so RXDAT acceptance is outside this run.
    home, dbid = 0x73, 0x50f
    with pytest.raises(ValueError, match="requires completed tagged grant/data"):
        _completed_read_ack(home, dbid, grant_seen=True, data_complete=False, tags=(1,))
    grant, expected = _completed_read_ack(
        home, dbid, grant_seen=True, data_complete=True, tags=(1, 1))
    grant = replace(grant, uid="controlled-home-0x73-txn-0x50f")
    assert snoop[0].wire_identity == (0x35, 0x50f)
    assert grant.wire_identity == (0x73, 0x50f)
    assert expected.checked_fields == snoop[1].checked_fields | {"fwdState", "pCrdType", "tagOp"}

    _, trace, receipts = await _run_tagged_leaf_transport(
        txrsp_env, txrsp_model, "hold", snoop, (grant, expected), single)
    old, new = (receipt.completion for receipt in receipts)
    assert (old.uid, new.uid) == (snoop[0].uid, grant.uid)
    assert old.accepted.edge == trace[0].pre and new.accepted.edge == trace[3].pre
    assert new.accepted.edge.accepts_mshr
    assert old.edge == trace[4].pre and new.edge == trace[5].pre

    # Change only the CompAck target in a captured response and replay it
    # through the same independent checker that the live monitor uses.
    checker = TxrspChecker()
    checker.expect(*snoop)
    checker.expect(grant, expected)
    for item in trace[:5]:
        checker.observe(item.pre, pipe_admitted=item.pre == old.accepted.edge)
        checker.check_head(item.post)
    assert checker.pending == (grant.uid,)
    wrong_target = replace(new.edge.out_payload, tgtID=0x35)
    error = f"UID '{grant.uid}', pre cycle {new.edge.cycle}.*wrong identity"
    with pytest.raises(AssertionError, match=error):
        checker.observe(replace(new.edge, out_payload=wrong_target))
    assert checker.pending == (grant.uid,)
    assert checker.observe(new.edge) == new
    for item in trace[6:]:
        assert checker.observe(item.pre) is None
        checker.check_head(item.post)
    checker.finish()

    with capsys.disabled():
        print(f"TXRSP same TxnID 0x50f targets=0x35/0x73 epoch={new.edge.epoch} "
              f"uids={old.uid}/{new.uid} writes={old.accepted.edge.cycle}/{new.accepted.edge.cycle} "
              f"pops={old.edge.cycle}/{new.edge.cycle} CHI={len(old.fields)}/{len(new.fields)} "
              "quiet=2 TgtID-only negative rejected")


def _reject_held_id_faults(pairs, trace, mask):
    """Replay only observation copies. Require the first wrong phase and UID."""
    pop, last = trace[3:5]
    old, new = pop.pre.out_payload, last.pre.out_payload
    stuck = replace(pop.post.out_payload, txnID=old.txnID)
    neighbor = replace(new, txnID=new.txnID ^ mask ^ (mask << 1))
    assert (neighbor.txnID ^ old.txnID).bit_count() == 1
    # The wrong neighboring bit must also fail the exact differential,
    # independently of the UID check in the paired FIFO.
    uid = pairs[1][0].uid
    with pytest.raises(AssertionError) as caught:
        _assert_single_output_bit_change(old, neighbor, mask, uid=uid)
    assert str(caught.value) == f"{uid}: expected txnID xor={mask:#05x}, observed {{'txnID': {mask << 1}}}"

    for index, phase, owner, word in (
        (1, "post", 0, new),       # replacing the stalled head on append
        (3, "pre", 0, new),        # retiring the tail first
        (3, "post", 1, stuck),     # old bit survives into the new head
        (4, "pre", 1, neighbor),   # one-bit change on the wrong wire
    ):
        edge = getattr(trace[index], phase)
        damaged = list(trace)
        damaged[index] = replace(trace[index], **{phase: replace(edge, out_payload=word)})
        with pytest.raises(AssertionError) as caught:
            _check_leaf_trace(pairs, damaged)
        expected_uid = pairs[owner][0].uid
        assert str(caught.value) == f"{phase} cycle={edge.cycle} uid={expected_uid} wrong identity"


async def _held_id_pair(txrsp_env, model, controls, mask, prefix, capsys):
    """Replay the same two leaf inputs with distinct UIDs and both entries live."""
    assert not txrsp_env.pending and not model.pending
    history = tuple((replace(offer, uid=f"{prefix}-{i}"), oracle)
                    for i, ((offer, oracle), _) in enumerate(controls))
    pairs = tuple((offer, control.post.out_payload)
                  for (offer, _), (_, control) in zip(history, controls, strict=True))
    _register_parent_history(txrsp_env, model, history)
    # Keep the same single-B leaf projection as the isolated arm. This
    # checks FIFO behavior only, without assigning parent scheduler credit.
    _, _, single = _slice_snoop_offers()
    trace = []
    for (offer, _), (_, control) in zip(history, controls, strict=True):
        pipe = isinstance(offer.payload, PipePayload)
        drive = Drive(pipe=offer, status=single) if pipe else Drive(mshr=offer)
        plan, write = await _edge(txrsp_env, model, drive, pressure=pipe, pipe_admitted=pipe,
                                  expect_mshr=None if pipe else True)
        assert write.pre.status == drive.status == control.pre.status
        assert (write.pre.pipe_valid, write.pre.mshr_valid) == (pipe, not pipe)
        assert write.pre.accepts_mshr == (not pipe) and plan.accepted.offer == offer
        assert not write.pre.out_ready and write.completion is None
        trace.append(write)
    assert txrsp_env.pending == tuple(offer.uid for offer, _ in history)
    _, held = await _edge(txrsp_env, model, Drive())
    assert not held.pre.out_ready and held.completion is None
    trace.append(held)
    trace.extend(await _finish_drain(txrsp_env, model, 2))
    receipts = _check_leaf_trace(pairs, trace)
    assert all(c.pre.out_ready and not c.pre.pipe_valid and not c.pre.mshr_valid
               for c in trace[3:])
    start = trace[0].pre.cycle
    for i, ((offer, oracle), receipt) in enumerate(zip(history, receipts, strict=True)):
        done = receipt.completion
        assert done.uid == offer.uid and done.accepted.edge.cycle == start + i
        assert done.edge.cycle == start + 3 + i
        assert (receipt.offer_q, receipt.consume_q) == (i, 2 - i)
        assert done.fields == oracle.checked_fields < receipt.compared_fields == OUTPUT_FIELDS
        assert oracle.project(done.edge.out_payload) == oracle.project(oracle.response)
    pop, last = trace[3:5]
    _assert_single_output_bit_change(trace[0].post.out_payload, pop.post.out_payload, mask, uid=prefix)
    _assert_single_output_bit_change(pop.pre.out_payload, last.pre.out_payload, mask, uid=prefix)
    _reject_held_id_faults(pairs, trace, mask)
    assert not txrsp_env.pending and not model.pending
    with capsys.disabled():
        print(f"TXRSP held {prefix} mask={mask:#05x} ids={pop.pre.out_payload.txnID:#05x}/"
              f"{last.pre.out_payload.txnID:#05x} writes={start}/{start+1} "
              f"pops={start+3}/{start+4} CHI={len(receipts[0].completion.fields)} "
              "relative=12 quiet=2 rejected=early,order,stuck,neighbor+mask")


def _withdraw_history():
    """Use the wait fixture's identities with all associated grant/data tags set."""
    history = []
    grants = [(0x73, dbid) for dbid in range(0x340, 0x34d)] + [None, (0x73, 0x55a)]
    for (original, expected), grant in zip(_compack_wait_history(), grants, strict=True):
        # Authored CHI obligations, independent of the constructor's field mask.
        if grant is None:
            offer = original
            fields = dict(tgtID=0x35, txnID=0x535, opcode=1, resp=0, respErr=0, traceTag=1)
            assert offer.payload == PipePayload(0, 0x35, 0x72, 0x535, 0, 1, 0, 0, 0, 1)
        else:
            home, dbid = grant
            tagged, expected = _completed_read_ack(
                home, dbid, grant_seen=True, data_complete=True, tags=(1, 1))
            offer = replace(tagged, uid=original.uid)
            assert offer.payload == replace(original.payload, traceTag=1)
            assert offer.payload == MshrPayload(home, dbid, 2, 1)
            fields = dict(tgtID=home, txnID=dbid, opcode=2, resp=0, respErr=0,
                          fwdState=0, pCrdType=0, tagOp=0, traceTag=1)
        assert expected.checked_fields == fields.keys()
        assert expected.project(expected.response) == fields
        history.append((offer, expected))
    assert len({offer.wire_identity for offer, _ in history}) == len(history)
    return tuple(history)


def _withdraw_replay(history, trace, gap, retry):
    """Replay detached observations through the same transaction checker."""
    checker = TxrspChecker()
    for offer, expected in history:
        checker.expect(offer, expected)
    waiter, expected = history[-1]
    if retry is not None:
        checker.expect(retry, expected)
    for cycle in trace:
        pre = cycle.pre
        accept = None
        if pre.mshr_valid:
            accept = pre.cycle < gap - 3 or (retry is not None and pre.cycle == gap + 2)
        done = checker.observe(pre, pipe_admitted=pre.pipe_valid, expect_mshr=accept)
        if pre.cycle == gap:
            checker.withdraw(waiter.uid, pre)
        checker.check_head(cycle.post)
        assert done == cycle.completion
    checker.finish()


def _withdraw_controls(history, trace, gap, retry, ack_word):
    """Only the checker sees the corrupt copies. Never drive or sample them."""
    def reject(index, reason, **changes):
        damaged = list(trace)
        damaged[index] = replace(trace[index], pre=replace(trace[index].pre, **changes))
        with pytest.raises(AssertionError, match=reason):
            _withdraw_replay(history, damaged, gap, retry)

    _withdraw_replay(history, trace, gap, retry)
    release_index = gap - trace[0].pre.cycle - 1
    reject(release_index, "MSHR acceptance mismatch", mshr_ready=True)
    # Ghost after a direct drain, duplicate after an explicit retry.
    reject(-2, "unexpected response" if retry is None else "duplicate response",
           out_valid=True, out_payload=ack_word)
    if retry is not None:
        reject(release_index + 3, "duplicate offer of terminal/accepted UID",
               mshr_uid=history[-1][0].uid)
    tail = history[13:] if retry else history[13:-1]
    for index, (_, oracle) in enumerate(tail, start=-2 - len(tail)):
        edge = trace[index].pre
        assert edge.consumes and edge.out_payload.wire_identity == oracle.response.wire_identity
        for field in sorted(oracle.checked_fields):
            wrong = replace(edge.out_payload, **{field: getattr(edge.out_payload, field) ^ 1})
            reason = "wrong identity" if field in ("tgtID", "txnID") else f"wrong fields {field}"
            reject(index, reason, out_payload=wrong)


async def _withdraw_arm(txrsp_env, model, history, words, reoffer, capsys):
    from suites.cache.l2.testbenches.txrsp.model import State

    arm = "retry" if reoffer else "drain"
    history = tuple((replace(x, uid=(arm, x.uid)), oracle) for x, oracle in history)
    prefix = history[:-1]
    waiter, expected = history[-1]
    _register_parent_history(txrsp_env, model, history)
    trace = []
    for offer, _ in prefix:
        pipe = isinstance(offer.payload, PipePayload)
        drive = Drive(pipe=offer) if pipe else Drive(mshr=offer)
        _, fill = await _edge(txrsp_env, model, drive, pipe_admitted=pipe,
                              expect_mshr=None if pipe else True)
        assert (fill.pre.pipe_valid, fill.pre.accepts_mshr) == (pipe, not pipe)
        assert not fill.pre.out_ready and fill.completion is None
        trace.append(fill)
    old = tuple(x.uid for x, _ in prefix)
    assert len(old) == 14 and txrsp_env.pending == old

    for pop in (False, False, True):
        plan, cycle = await _edge(txrsp_env, model, Drive(mshr=waiter, out_ready=pop),
                                  expect_mshr=False)
        trace.append(cycle)
        assert not cycle.pre.mshr_ready and cycle.post.mshr_ready == pop
        assert not cycle.mshr_accepted and plan.accepted is None
        assert cycle.pre.consumes == pop and model.state(waiter.uid) is State.OFFERED
        for edge in (cycle.pre, cycle.post):
            assert edge.mshr_valid and not edge.pipe_valid and edge.status == Drive().status
            assert (edge.mshr_uid, edge.mshr_payload) == (waiter.uid, waiter.payload)
        assert txrsp_env.pending == (old[1:] if pop else old)
    release = trace[-1]
    assert release.completion.uid == old[0]

    for withdraw in (waiter.uid, None):
        plan, idle = await _edge(txrsp_env, model, Drive(), pressure=withdraw is not None,
                                 withdraw=withdraw)
        trace.append(idle)
        assert idle.pre.normal_edge and idle.pre.native_tick < idle.post.native_tick
        assert plan.withdraw == withdraw and plan.accepted is None
        for edge in (idle.pre, idle.post):
            assert edge.mshr_ready and not edge.mshr_valid and not edge.pipe_valid
            assert not edge.out_ready and edge.status == Drive().status
        assert idle.completion is None and not idle.mshr_accepted
        assert txrsp_env.pending == tuple(x.offer.uid for x in model.pending) == old[1:]
        assert model.state(waiter.uid) is State.CANCELLED

    common = tuple(trace)
    gap = release.pre.cycle + 1
    retry = None
    accepted = list(prefix)
    if reoffer:
        retry = replace(waiter, uid=(arm, "new-attempt"))
        assert retry.uid != waiter.uid and retry.payload == waiter.payload
        _register_parent_history(txrsp_env, model, ((retry, expected),))
        plan, write = await _edge(txrsp_env, model, Drive(mshr=retry), expect_mshr=True)
        assert write.pre.cycle == gap + 2 and write.pre.accepts_mshr
        assert plan.accepted.offer == retry and write.completion is None
        assert txrsp_env.pending == old[1:] + (retry.uid,)
        trace.append(write)
        accepted.append((retry, expected))

    drain = await _finish_drain(txrsp_env, model, len(accepted) - 1)
    trace.extend(drain)
    assert all(c.pre.out_ready and not c.pre.mshr_valid and not c.pre.pipe_valid for c in drain)
    assert all(not c.pre.out_valid and not c.post.out_valid for c in drain[-2:])
    assert model.state(waiter.uid) is State.CANCELLED
    assert not txrsp_env.pending and not model.pending
    writes = [c.pre for c in trace if c.pre.pipe_valid or c.pre.accepts_mshr]
    reads = [c.completion for c in trace if c.pre.consumes]
    assert [e.mshr_uid for e in writes if e.cycle >= release.pre.cycle] == (
        [retry.uid] if retry else [])
    for (offer, oracle), write, done in zip(accepted, writes, reads, strict=True):
        assert done.uid == offer.uid != waiter.uid and done.accepted.offer == offer
        assert done.accepted.edge == write and done.edge.cycle > write.cycle
        assert done.fields == oracle.checked_fields
        assert oracle.project(done.edge.out_payload) == oracle.project(oracle.response)

    # Compare every valid head to its isolated control, including blocked
    # cycles. No assertion of absolute values for the remaining fields.
    retired = 0
    for offset, cycle in enumerate(trace):
        pre, post = cycle.pre, cycle.post
        assert pre.cycle == post.cycle == trace[0].pre.cycle + offset
        assert pre.epoch == post.epoch == release.pre.epoch
        if pre.out_valid:
            assert pre.out_payload == words[retired]
        retired += int(pre.consumes)
        if post.out_valid:
            assert post.out_payload == words[retired]
    assert retired == len(accepted)
    _withdraw_controls(history, trace, gap, retry, words[-1])
    with capsys.disabled():
        print(f"TXRSP withdraw {arm} epoch={release.pre.epoch} pop={release.pre.cycle} "
              f"ready_gap={gap}/{gap+1} retry_at={writes[-1].cycle if retry else None} "
              f"ordered={retired} last={reads[-1].edge.cycle} quiet=2 relative=12 "
              f"rejected=early,{'duplicate,revival,6+9' if retry else 'ghost,6'}")
    return common


@pytest.mark.scenario("SC-TXRSP-MSHR-WITHDRAW")
async def test_tagged_compack_withdraw_and_reoffer(txrsp_env, txrsp_model, capsys):
    """Leaf-only withdrawal. Parent permission and continuous-valid recovery are separate."""
    history = _withdraw_history()
    words = tuple(word for _, word in await _isolated_heads(txrsp_env, txrsp_model, history))
    direct = await _withdraw_arm(txrsp_env, txrsp_model, history, words, False, capsys)
    assert not txrsp_model.assert_reset()
    reset = await txrsp_env.reset(hold_cycles=1)
    txrsp_model.release_reset()
    assert reset.released.epoch == txrsp_model.epoch == reset.before.epoch + 1
    assert not reset.before.out_valid and not reset.released.out_valid
    repeated = await _withdraw_arm(txrsp_env, txrsp_model, history, words, True, capsys)
    for left, right in zip(direct, repeated, strict=True):
        for a, b in ((left.pre, right.pre), (left.post, right.post)):
            assert (a.mshr_ready, a.block_mshr, a.block_sink_b, a.out_valid) == (
                b.mshr_ready, b.block_mshr, b.block_sink_b, b.out_valid)
            if a.out_valid:
                assert a.out_payload == b.out_payload


def _selection_replay(history, writes, trace, isolated):
    """Check detached observations with the original admission schedule and CHI masks."""
    checker = TxrspChecker()
    for offer, oracle in history:
        checker.expect(offer, oracle)
    delivered = []
    for cycle in trace:
        edge = cycle.pre
        selected = writes.get(edge.cycle)
        done = checker.observe(
            edge, pipe_admitted=isinstance(selected, PipePayload),
            expect_mshr=isinstance(selected, MshrPayload))
        if edge.out_valid:
            assert edge.out_payload == isolated[len(delivered)], "pre transport mismatch"
        if done is not None:
            delivered.append(done.uid)
        checker.check_head(cycle.post)
        if cycle.post.out_valid:
            assert cycle.post.out_payload == isolated[len(delivered)], "post transport mismatch"
        assert done == cycle.completion
    checker.finish()
    assert delivered == [offer.uid for offer, _ in history]


def _selection_faults(history, writes, trace, isolated, blocked, contest):
    """Change only observations. Never drive or sample the altered snapshots."""
    _selection_replay(history, writes, trace, isolated)

    rejected = []

    def reject(index, reason, **changes):
        damaged = list(trace)
        damaged[index] = replace(trace[index], pre=replace(trace[index].pre, **changes))
        with pytest.raises(AssertionError, match=reason):
            _selection_replay(history, writes, damaged, isolated)

        rejected.append(reason)

    for index in blocked:
        assert trace[index].pre.mshr_valid and not trace[index].pre.mshr_ready
        reject(index, "MSHR acceptance mismatch", mshr_ready=True)
    if not contest:
        return rejected

    pipe, ack = trace[-4].pre.out_payload, trace[-3].pre.out_payload
    assert (pipe, ack) == isolated[-2:]
    reject(-4, "out-of-order", out_payload=ack)
    for index, word, other in ((-4, pipe, ack), (-3, ack, pipe)):
        for name in ("tgtID", "txnID", "opcode"):
            mixed = replace(word, **{name: getattr(other, name)})
            assert mixed != word
            reason = "wrong fields opcode" if name == "opcode" else "wrong identity"
            reject(index, reason, out_payload=mixed)
        # dbID is outside these CHI masks. Change the first visible head so
        # this control specifically exercises comparison to the isolated word.
        earlier = trace[index - 1]
        assert earlier.post.out_payload == word
        altered = replace(word, dbID=word.dbID ^ 1)
        damaged = list(trace)
        damaged[index - 1] = replace(earlier, post=replace(earlier.post, out_payload=altered))
        with pytest.raises(AssertionError, match="post transport mismatch"):
            _selection_replay(history, writes, damaged, isolated)
        rejected.append("post transport mismatch")
    return rejected


async def _selection_arm(txrsp_env, model, controls, words, arm, capsys):
    """Exercise CP-TXRSP-SELECT in isolation from all formal samplers."""
    full, contest = arm == "full", arm == "contest"
    entries = tuple((replace(x, uid=(arm, x.uid)), oracle) for x, oracle in controls)
    prefix = entries[:16 if full else 14]
    witness, waiter = entries[-2][0], entries[-1][0]
    tail = entries[-2:] if contest else entries[-1:]
    history = prefix if full else prefix + tail
    isolated = tuple(words[x.wire_identity] for x, _ in history)
    _register_parent_history(txrsp_env, model, history)
    trace, writes, blocked = [], {}, []
    pending = []

    async def step(drive, selected=None, *, pressure=False):
        pipe, mshr = drive.pipe, drive.mshr
        accept = None if mshr is None else selected == mshr
        plan, cycle = await _edge(
            txrsp_env, model, drive, pressure=pressure, expect_mshr=accept,
            pipe_admitted=pipe is not None and selected == pipe)
        for edge in (cycle.pre, cycle.post):
            assert edge.out_ready == drive.out_ready and edge.status == Drive().status
            assert (edge.pipe_valid, edge.mshr_valid) == (pipe is not None, mshr is not None)
            if pipe:
                assert (edge.pipe_uid, edge.pipe_payload) == (pipe.uid, pipe.payload)
            if mshr:
                assert (edge.mshr_uid, edge.mshr_payload) == (mshr.uid, mshr.payload)
        if mshr and not accept:
            blocked.append(len(trace))
        trace.append(cycle)
        assert cycle.pre.consumes == drive.out_ready  # All requested pops have an old head.
        if drive.out_ready:
            retiring = pending.pop(0)
            assert cycle.completion.uid == retiring
        else:
            assert cycle.completion is None
        if selected is None:
            assert plan.accepted is None
        else:
            assert plan.accepted.offer == selected
            writes[cycle.pre.cycle] = selected.payload
            pending.append(selected.uid)
        assert txrsp_env.pending == tuple(pending) == tuple(x.offer.uid for x in model.pending)
        return cycle

    for offer, _ in prefix:
        drive = Drive(pipe=offer) if isinstance(offer.payload, PipePayload) else Drive(mshr=offer)
        await step(drive, offer)
    assert len(pending) == len(prefix)
    if full:
        # Rejected probes are deliberately absent from the delivery ledger.
        dual = Drive(pipe=witness, mshr=waiter)
        held = await step(dual, pressure=True)
        assert held.pre.out_payload == held.post.out_payload == isolated[0]
        release = await step(replace(dual, out_ready=True), pressure=True)
        assert release.pre.out_payload == isolated[0] and release.post.out_payload == isolated[1]
        assert len(pending) == 15
        await step(Drive(), pressure=True)
    else:
        for _ in range(2):
            wait = await step(Drive(mshr=waiter))
            assert not wait.post.mshr_ready
        release = await step(Drive(mshr=waiter, out_ready=True))
        assert release.post.mshr_ready and len(pending) == 13
        if contest:
            dual = Drive(pipe=witness, mshr=waiter, out_ready=True)
            won = await step(dual, witness, pressure=True)
            assert won.pre.cycle == release.pre.cycle + 1 and not won.pre.mshr_ready
            assert len(pending) == 13 and pending[-1] == witness.uid
        accepted = await step(Drive(mshr=waiter, out_ready=not contest), waiter)
        assert accepted.pre.cycle == release.pre.cycle + 1 + int(contest)
        assert accepted.pre.accepts_mshr and pending[-1] == waiter.uid

    drain = await _finish_drain(txrsp_env, model, len(pending))
    trace.extend(drain)
    assert all(c.pre.out_ready and not c.pre.pipe_valid and not c.pre.mshr_valid for c in drain)
    assert all(not c.pre.out_valid and not c.post.out_valid for c in drain[-2:])
    for offset, cycle in enumerate(trace):
        assert cycle.pre.cycle == cycle.post.cycle == trace[0].pre.cycle + offset
        assert cycle.pre.epoch == cycle.post.epoch == release.pre.epoch
    reads = [c.completion for c in trace if c.pre.consumes]
    for (offer, oracle), written, done in zip(history, writes, reads, strict=True):
        assert done.uid == offer.uid and done.accepted.offer == offer
        assert done.accepted.edge.cycle == written < done.edge.cycle
        assert writes[written] == offer.payload
        assert done.fields == oracle.checked_fields
        assert oracle.project(done.edge.out_payload) == oracle.project(oracle.response)
    rejected = _selection_faults(history, writes, trace, isolated, blocked, contest)
    assert len(rejected) == len(blocked) + (9 if contest else 0)
    with capsys.disabled():
        print(f"TXRSP select {arm} blocked={[trace[i].pre.cycle for i in blocked]} "
              f"pop={release.pre.cycle} subsequent_writes={[n for n in writes if n > release.pre.cycle]} "
              f"ordered={len(reads)} tail={[(d.uid, d.edge.cycle) for d in reads[-2:]]} "
              f"quiet=2 relative=12 early_rejected={len(blocked)} "
              f"mixed_order_transport_rejected={len(rejected) - len(blocked)}")
    return trace[:len(prefix) + 3]


@pytest.mark.scenario("SC-TXRSP-SELECT-LEAF")
async def test_tagged_selection_during_continuous_wait(txrsp_env, txrsp_model, capsys):
    """Compare uninterrupted CompAck with and without a competing tagged SnpResp."""
    ledger = _withdraw_history()  # Tagged grants and snoop only, no withdrawal.
    snoops, _, _ = _slice_snoop_offers()
    controls = ledger[:-1] + snoops[13:16] + ledger[-1:]
    for (_, oracle), txn in zip(controls[14:17], (0x50d, 0x50e, 0x50f), strict=True):
        assert oracle.project(oracle.response) == dict(
            tgtID=0x35, txnID=txn, opcode=1, resp=0, respErr=0, traceTag=1)
    assert controls[-1][0].wire_identity == (0x73, 0x55a)
    words = {offer.wire_identity: word for offer, word in
             await _isolated_heads(txrsp_env, txrsp_model, controls)}
    assert len(words) == len(controls)
    common = await _selection_arm(txrsp_env, txrsp_model, controls, words, "alone", capsys)
    for arm in ("contest", "full"):
        assert not txrsp_model.assert_reset()
        reset = await txrsp_env.reset(hold_cycles=1)
        txrsp_model.release_reset()
        assert reset.released.epoch == txrsp_model.epoch == reset.before.epoch + 1
        assert not reset.before.out_valid and not reset.released.out_valid
        observed = await _selection_arm(txrsp_env, txrsp_model, controls, words, arm, capsys)
        if arm == "contest":
            for left, right in zip(common, observed, strict=True):
                for a, b in ((left.pre, right.pre), (left.post, right.post)):
                    assert (a.mshr_ready, a.block_mshr, a.block_sink_b, a.out_valid) == (
                        b.mshr_ready, b.block_mshr, b.block_sink_b, b.out_valid)
                    if a.out_valid:
                        assert a.out_payload == b.out_payload


# CP-TXRSP-STATUS-12/34, HIT-COUNT and THRESHOLDS (design lines 390-417).
# Fixed leaf characterizations only. Do not use the sampler's classifier
# or the observed blocks to predict these vectors.
_FLOW_12 = (
    (1, 2, 0, 0, "010"), (1, 0, 2, 0, "100"),
    (1, 2, 0, 1, "100"), (1, 0, 2, 1, "010"),
    (0, 2, 0, 0, "100"), (0, 0, 2, 1, "100"),
    (0, 2, 0, 1, "100"), (0, 0, 2, 0, "100"),
)
_FLOW_34 = (
    (1, 2, 2, 0, "010"), (1, 0, 2, 1, "010"),
    (1, 0, 2, 0, "100"), (0, 2, 2, 0, "100"),
    (0, 0, 2, 1, "100"), (1, 2, 0, 0, "100"),
    (1, 0, 0, 1, "100"),
)
_FLOW_LIMITS = {
    # (occupancy, active prefix): Pipe absent, Pipe present
    (13, 0): ("100", "000"), (14, 0): ("010", "010"),
    (15, 0): ("010", "010"), (15, 1): ("011", "011"),
    (16, 0): ("011", "011"), (16, 1): ("011", "011"),
    (16, 2): ("011", "011"), (16, 3): ("011", "011"),
}
_FLOW_THRESHOLD_CP = frozenset({"CP-TXRSP-THRESHOLDS"})


def _flow_slots(hits):
    return (PipeStatus(1, 2, 2, 0),) * hits + Drive().status[hits:]


def _flow_check(edge, anchor, drive, control, q):
    """Compare one between-edge observation against the preceding checked head."""
    assert edge.phase == "between" and not edge.reset, "phase"
    assert (edge.native_tick, edge.cycle, edge.epoch) == (
        anchor.native_tick, anchor.cycle, anchor.epoch), "time"
    assert edge.status == drive.status, "status slots"
    assert edge.out_valid and edge.out_payload == anchor.out_payload, "stalled head"
    assert not edge.out_ready and not edge.consumes and not edge.accepts_mshr
    assert not edge.mshr_valid and edge.mshr_uid is None
    assert edge.pipe_valid == (drive.pipe is not None), "valid restoration"
    assert edge.pipe_uid == (drive.pipe.uid if drive.pipe else None)
    assert not any(value for _, value in edge.pipe_payload.items()), "valid-only probe"
    sample = edge.coverage_snapshot(sampler_snapshot_type, sampler_status_type, occupancy=q)
    assert sample.control == control, ("flow control", q, drive, sample.control, control)
    return sample


def _flow_pending(txrsp_env, model, ledger):
    ids = tuple(offer.uid for offer, _ in ledger)
    assert txrsp_env.pending == ids == tuple(entry.offer.uid for entry in model.pending)
    assert tuple(entry.offer for entry in model.pending) == tuple(o for o, _ in ledger)


async def _flow_window(txrsp_env, model, ledger, anchor, sampler):
    """Use one unchanged queue history for all perturbations at this occupancy."""
    q = len(ledger)
    head, expected = ledger[0]
    assert anchor.phase == "post" and anchor.out_valid and anchor.epoch == model.epoch
    assert anchor.out_payload.wire_identity == head.wire_identity
    assert expected.project(anchor.out_payload) == expected.project(expected.response)
    rejected = 0

    async def observe(drive, control, cp=None, prior=None):
        edge = await txrsp_env.probe(drive, pressure=True)
        _flow_pending(txrsp_env, model, ledger)
        sample = _flow_check(edge, anchor, drive, control, q)
        if cp:
            sampler.sample_flow_probe(sample, compared=cp, previous=prior)
        return edge, sample

    def reject(edge, drive, control, reason, **fault):
        nonlocal rejected
        with pytest.raises(AssertionError, match=reason):
            _flow_check(replace(edge, **fault), anchor, drive, control, q)
        rejected += 1

    if q == 13:
        for index, rows in enumerate((_FLOW_12, _FLOW_12, _FLOW_34, _FLOW_34)):
            cp = frozenset({"CP-TXRSP-STATUS-12" if index < 2 else "CP-TXRSP-STATUS-34"})
            for valid, channel, tx, task, vector in rows:
                slot = PipeStatus(valid, channel, tx, task)
                slots = list(Drive().status)
                slots[index] = slot
                base = Drive(status=tuple(slots))
                edge, sample = await observe(base, vector, cp)
                reject(edge, base, vector, "flow control", block_mshr=not edge.block_mshr)
                # Hold the selected bit and all other slots fixed. Exercise
                # each low/high bit independently on both hit and miss rows.
                for axis in ("channel", "tx_channel"):
                    for bit in (1, 4):
                        slots[index] = replace(slot, **{axis: getattr(slot, axis) ^ bit})
                        noisy = Drive(status=tuple(slots))
                        changed, _ = await observe(noisy, vector, cp, sample)
                        reject(changed, noisy, vector, "status slots", status=base.status)
                        restored, sample = await observe(base, vector, cp)
                        assert restored == edge
        prior = None
        for n, vector in ((0, "100"), (1, "010"), (2, "010"),
                          (3, "011"), (4, "011"), (3, "011")):
            drive = Drive(status=_flow_slots(n))
            edge, prior = await observe(drive, vector, frozenset({"CP-TXRSP-HIT-COUNT"}), prior)
            if n == 4:
                reject(edge, drive, vector, "flow control", block_sink_b=False)
        reject(edge, drive, vector, "flow control", block_sink_b=False)
        reject(edge, drive, vector, "time", native_tick=edge.native_tick + 1)
        reject(edge, drive, vector, "time", epoch=edge.epoch + 1)
        reject(edge, drive, vector, "stalled head",
               out_payload=replace(edge.out_payload, txnID=ledger[1][0].payload.txnID))

    # Idle data is zero in the transaction driver. Use exactly those bits
    # so that valid alone changes. This probe must never cross a clock edge.
    pulse = Offer("between-only", PipePayload(0, 0, 0, 0, 0, 0, 0, 0, 0, 0))
    for (level, hits), (low, high) in _FLOW_LIMITS.items():
        if level != q:
            continue
        off = Drive(status=_flow_slots(hits))
        on = replace(off, pipe=pulse)
        baseline, _ = await observe(off, low, _FLOW_THRESHOLD_CP)
        active, _ = await observe(on, high, _FLOW_THRESHOLD_CP)
        # probe clears valid with the original slots. Explicitly measure
        # that combination again before separately clearing the status.
        back, _ = await observe(off, low, _FLOW_THRESHOLD_CP)
        assert back == baseline
        assert active.pipe_payload == baseline.pipe_payload
        reject(back, off, low, "valid restoration", pipe_valid=True)
        reject(active, on, high, "flow control", mshr_ready=True)
        if hits:
            reject(back, off, low, "status slots", status=Drive().status)
    idle, _ = await observe(Drive(), _FLOW_LIMITS[q, 0][0])
    assert idle.status == Drive().status and not idle.pipe_valid
    return rejected


async def _flow_pop(txrsp_env, model, ledger, anchor, sampler):
    q = len(ledger)
    before, after = {14: ("010", "100"), 16: ("011", "010")}[q]
    old, old_spec = ledger[0]
    new, new_spec = ledger[1]
    _flow_pending(txrsp_env, model, ledger)
    plan, cycle = await _edge(txrsp_env, model, Drive(out_ready=True))
    pre, post = cycle.pre, cycle.post
    assert pre.cycle == post.cycle == anchor.cycle + 1
    assert pre.epoch == post.epoch == anchor.epoch
    assert anchor.native_tick <= pre.native_tick < post.native_tick
    assert pre.phase == "pre" and post.phase == "post"
    assert pre.out_payload == anchor.out_payload and pre.consumes
    assert not post.consumes and plan.accepted is None
    assert plan.due.offer == old and cycle.completion.uid == old.uid
    assert cycle.completion.fields == old_spec.checked_fields
    for edge, offer, spec in ((pre, old, old_spec), (post, new, new_spec)):
        assert edge.out_valid and edge.out_ready and not edge.reset
        assert not edge.pipe_valid and not edge.mshr_valid and edge.status == Drive().status
        assert edge.out_payload.wire_identity == offer.wire_identity
        assert spec.project(edge.out_payload) == spec.project(spec.response)
    left = pre.coverage_snapshot(sampler_snapshot_type, sampler_status_type, occupancy=q)
    right = post.coverage_snapshot(sampler_snapshot_type, sampler_status_type, occupancy=q-1)
    assert (left.control, right.control) == (before, after)
    _flow_pending(txrsp_env, model, ledger[1:])
    sampler.sample_flow_release(left, right, compared=_FLOW_THRESHOLD_CP)
    return cycle


@pytest.mark.scenario("SC-TXRSP-FLOW-STATUS-12", "SC-TXRSP-FLOW-STATUS-34",
                      "SC-TXRSP-FLOW-COUNT-LEAF", "SC-TXRSP-FLOW-LIMIT-LEAF")
async def test_flow_fixed_head_and_release_windows(txrsp_env, txrsp_model, capsys):
    """Reuse tagged identities with a leaf-only schedule and fixed candidate controls."""
    history, _, _ = _slice_snoop_offers()
    model = txrsp_model
    _register_parent_history(txrsp_env, model, history)
    sampler = TxrspCoverage(diagnostic=True)
    ledger, delivered, windows = [], [], []
    rejected = 0
    for number, item in enumerate(history, 1):
        offer, _ = item
        assert len(ledger) < 16
        plan, write = await _edge(txrsp_env, model, Drive(pipe=offer), pipe_admitted=True)
        assert plan.accepted.offer == offer and not write.pre.consumes
        assert write.pre.pipe_uid == offer.uid and write.pre.pipe_valid
        assert write.pre.status == Drive().status and not write.pre.mshr_valid
        ledger.append(item)
        _flow_pending(txrsp_env, model, ledger)
        if number not in (13, 14, 16, 17):
            continue
        q = len(ledger)
        assert q == {13: 13, 14: 14, 16: 15, 17: 16}[number]
        anchor = write.post
        rejected += await _flow_window(txrsp_env, model, ledger, anchor, sampler)
        windows.append((q, anchor.cycle, anchor.native_tick, anchor.epoch, ledger[0][0].uid))
        if q in (14, 16):
            pop = await _flow_pop(txrsp_env, model, ledger, anchor, sampler)
            delivered.append(pop.completion.uid)
            ledger.pop(0)
    drained = await _finish_drain(txrsp_env, model, len(ledger))
    for cycle, (offer, spec) in zip(drained[:-2], ledger, strict=True):
        assert cycle.pre.consumes and not cycle.pre.pipe_valid and not cycle.pre.mshr_valid
        assert cycle.completion.uid == offer.uid and cycle.completion.fields == spec.checked_fields
        delivered.append(cycle.completion.uid)
    assert delivered == [offer.uid for offer, _ in history]
    assert len(set(delivered)) == len(history) == 17
    assert not txrsp_env.pending and not model.pending
    for cycle in drained[-2:]:
        assert cycle.pre.out_ready and not cycle.pre.out_valid and not cycle.post.out_valid
        assert not cycle.pre.pipe_valid and not cycle.pre.mshr_valid
    points = sampler.diagnostics["G-TXRSP-FLOW"].report()["points"]
    counts = {point["name"]: point["counts"] for point in points}
    assert {key: len(value) for key, value in counts.items()} == {
        "status12": 12, "status34": 12, "hit_count": 6,
        "threshold_control": 16, "release_control": 2,
    }
    assert all(n > 0 for bins in counts.values() for n in bins.values())
    for q, h in _FLOW_LIMITS:
        assert counts["threshold_control"][f"{q}/{h}/0"] == 2
        assert counts["threshold_control"][f"{q}/{h}/1"] == 1
    assert counts["hit_count"] == {"0": 1, "1": 1, "2": 1, "3": 2, "4": 1, "4_to_3": 1}
    assert counts["release_control"] == {"14/010/13/100": 1, "16/011/15/010": 1}
    assert all(group.report()["samples"] == 0 for group in sampler.groups.values())
    with capsys.disabled():
        print(f"TXRSP FLOW diagnostic (Q,cycle,tick,epoch,head)={windows} "
              f"released={delivered[:2]} delivered={len(delivered)} quiet=2 rejected={rejected}")
        print(f"TXRSP FLOW diagnostic buckets={counts}")


# Only the observed controls are shared with the full-pressure case.
# Neither this table nor the diagnostic slots confer parent eligibility.
_PIPE_COMMIT_CONTROL = {
    (13, 0): "000", (13, 1): "010", (13, 3): "011",
    (15, 0): "010", (15, 1): "011", (16, 0): "011",
}


def _check_stalled_pipe(cycle, offer, q, hits):
    """Observe the offer across the rise, including its four actual status slots."""
    pre, post = cycle.pre, cycle.post
    assert pre.normal_edge and post.phase == "post" and not post.reset
    assert pre.native_tick < post.native_tick
    assert (pre.cycle, pre.epoch) == (post.cycle, post.epoch)
    assert cycle.completion is None and pre.out_payload == post.out_payload
    for edge in (pre, post):
        assert edge.pipe_valid and (edge.pipe_uid, edge.pipe_payload) == (offer.uid, offer.payload)
        assert not edge.mshr_valid and not edge.accepts_mshr
        assert edge.status == _flow_slots(hits)
        assert edge.out_valid and not edge.out_ready and not edge.consumes
    control = pre.coverage_snapshot(sampler_snapshot_type, sampler_status_type, occupancy=q).control
    assert control == _PIPE_COMMIT_CONTROL[q, hits]
    return control


def _check_full_stall(plan, cycle, rejected, txrsp_env, model, initial, capsys):
    """Reuse the original refused marker and subsequent checked drain at Q16."""
    assert plan.accepted is None and cycle.completion is None
    assert len(initial) == 16 and rejected not in initial
    assert txrsp_env.pending == tuple(x.uid for x in initial) == tuple(x.offer.uid for x in model.pending)
    control = _check_stalled_pipe(cycle, rejected, 16, 0)
    assert control == _PIPE_COMMIT_CONTROL[15, 1]
    with capsys.disabled():
        print(f"TXRSP capacity Q16/H0 edge={cycle.pre.cycle} control={control} "
              f"refused={rejected.uid} pending=16")


async def _pipe_commit_arm(txrsp_env, model, prefix, tail, words, hits, capsys):
    q = len(prefix)
    history = tuple((replace(offer, uid=(q, hits, offer.uid)), spec)
                    for offer, spec in (*prefix, tail))
    _register_parent_history(txrsp_env, model, history)
    fifo = PairedFifo((offer, words[offer.wire_identity]) for offer, _ in history)
    before = []
    for index, (offer, _) in enumerate(history):
        _flow_pending(txrsp_env, model, history[:index])
        slots = _flow_slots(hits if index == q else 0)
        plan, cycle = await _edge(txrsp_env, model, Drive(pipe=offer, status=slots),
                                  pressure=True, pipe_admitted=True)
        assert plan.accepted.offer == offer and plan.due is None
        fifo.observe(cycle)
        _flow_pending(txrsp_env, model, history[:index + 1])
        if index < q:
            for edge in (cycle.pre, cycle.post):
                assert edge.status == Drive().status and edge.pipe_valid and not edge.mshr_valid
                assert not edge.out_ready and not edge.consumes
                before.append((edge.pipe_payload, edge.mshr_ready, edge.block_mshr,
                               edge.block_sink_b, edge.out_valid,
                               edge.out_payload if edge.out_valid else None))

    marker = history[-1][0]
    control = _check_stalled_pipe(cycle, marker, q, hits)
    assert before[-1][-1] == cycle.pre.out_payload == words[prefix[0][0].wire_identity]
    assert not fifo.reads and fifo.writes[-1] == (marker.uid, cycle.pre.cycle)
    # Remove both valid and the fabricated statuses before the next edge.
    idle = await txrsp_env.probe(Drive(), pressure=True)
    _flow_check(idle, cycle.post, Drive(), _FLOW_LIMITS[q + 1, 0][0], q + 1)
    _flow_pending(txrsp_env, model, history)
    drain = await _finish_drain(txrsp_env, model, q + 1)
    for item in drain:
        assert item.pre.out_ready and not item.pre.pipe_valid and not item.pre.mshr_valid
        assert item.pre.status == Drive().status
        fifo.observe(item)
    receipts = fifo.finish()
    assert (fifo.peak, fifo.overlaps, fifo.quiet) == (q + 1, 0, 2)
    for (expected, spec), receipt in zip(history, receipts, strict=True):
        done = receipt.completion
        assert done.uid == expected.uid and done.fields == spec.checked_fields
        assert len(done.fields) == 6 and receipt.compared_fields == OUTPUT_FIELDS
        assert spec.project(done.edge.out_payload) == spec.project(spec.response)
    last = receipts[-1].completion
    assert last.accepted.edge == cycle.pre and last.edge.cycle == cycle.pre.cycle + q + 1
    assert not txrsp_env.pending and not model.pending
    with capsys.disabled():
        print(f"TXRSP capacity Q{q}/H{hits} edge={cycle.pre.cycle} control={control} "
              f"epoch={idle.epoch} old={idle.out_payload.txnID:#x} marker={marker.payload.txnID:#x} "
              f"drained={len(receipts)} tail={last.edge.cycle} quiet={fifo.quiet}")
    return before, marker.payload, tuple(r.completion.edge.out_payload for r in receipts)


@pytest.mark.scenario("SC-TXRSP-PIPE-CAPACITY")
async def test_pipe_capacity_status_through_commit(txrsp_env, txrsp_model, capsys):
    """Compare equal histories with only the diagnostic commit slots changed."""
    snoops, _, _ = _slice_snoop_offers()
    controls = snoops[:15] + snoops[16:]
    words = {offer.wire_identity: word for offer, word in
             await _isolated_heads(txrsp_env, txrsp_model, controls)}
    assert len(words) == len(controls) == 16
    baseline = {}
    for q, hits in ((13, 0), (13, 1), (13, 3), (15, 0), (15, 1)):
        if baseline:
            assert not txrsp_model.assert_reset()
            reset = await txrsp_env.reset(hold_cycles=1)
            txrsp_model.release_reset()
            assert reset.released.epoch == txrsp_model.epoch == reset.before.epoch + 1
            assert not reset.before.out_valid and not reset.released.out_valid
        observed = await _pipe_commit_arm(
            txrsp_env, txrsp_model, controls[:q], controls[-1], words, hits, capsys)
        if hits == 0:
            baseline[q] = observed
        else:
            assert observed == baseline[q], (q, hits, "prefix, marker or drain changed")


def _compack_identity(beat):
    return beat.home, beat.dbid, 0x02


def _response_identity(payload):
    return payload.tgtID, payload.txnID, payload.opcode


def _check_first_packet_read(beats, accepted, delivered, grants, grant_ack):
    """Check the separate CHI CompAck and TileLink read obligations."""
    first = beats[0]
    for responses in (accepted, delivered):
        assert len(responses) == 1, "expected one CompAck per interface"
        edge, identity = responses[0]
        assert first.edge < edge, "CompAck before matching first beat"
        assert identity == _compack_identity(first), "wrong CompAck identity"
    assert accepted[0][0] < delivered[0][0], "CompAck consumed before leaf acceptance"
    # GrantData can start before all data is received, so compare each beat
    # with its own data event and require both grants and a matching GrantAck.
    assert [beat.data_id for beat in beats] == [0, 2], "read incomplete: missing CompData"
    assert all(_compack_identity(beat) == _compack_identity(first) for beat in beats)
    assert len(grants) == 2, "read incomplete: missing GrantData"
    for beat, (edge, sink, data) in zip(beats, grants, strict=True):
        assert beat.edge < edge and data == beat.data, "GrantData does not match CompData"
    assert grants[0][1] == grants[1][1] == grant_ack[1], "wrong GrantAck sink"
    assert grants[-1][0] < grant_ack[0], "GrantAck before full read data"
    return grant_ack[0]


@pytest.mark.scenario("SC-TXRSP-EMPTY-FIRST")
@pytest.mark.parametrize("capture", FIRST_PACKET_CAPTURES)
async def test_first_packet_compack_replay(txrsp_env, txrsp_model, capsys, capture):
    """Replay the measured CompAck traffic through the registered TXRSP leaf."""
    replay = load_first_packet(capture)
    beats, grants, grant_ack = replay.read.beats, replay.read.grants, replay.read.grant_ack
    offer_edge, mshr_word = replay.accepted
    out_edge, out_word = replay.delivered
    first = beats[0]
    assert (first.home, first.dbid) == (2, 0x50f)
    assert mshr_word.traceTag == out_word.traceTag == 0
    assert out_edge <= replay.link_edge
    assert replay.link_identity == _compack_identity(first)
    _check_first_packet_read(
        beats, ((offer_edge, _response_identity(mshr_word)),),
        ((out_edge, _response_identity(out_word)),), grants, grant_ack,
    )
    _, expected = _parent_compack(capture, home=first.home, grant_dbid=first.dbid,
                                 associated_tags_set=False)
    offer = Offer(capture, mshr_word)
    _register_parent_history(txrsp_env, txrsp_model, ((offer, expected),))

    accepted, delivered = [], []
    for edge, out_ready in replay.ready_edges:
        drive = Drive(mshr=offer if edge == offer_edge else None, out_ready=out_ready)
        _, observed = await _edge(txrsp_env, txrsp_model, drive, expect_mshr=True if drive.mshr else None)
        if observed.pre.accepts_mshr:
            payload = observed.pre.mshr_payload
            accepted.append((edge, _response_identity(payload)))
            assert not observed.pre.out_valid and observed.post.out_valid
        if observed.pre.consumes:
            completion = observed.completion
            assert completion.uid == offer.uid and completion.fields == expected.checked_fields
            payload = observed.pre.out_payload
            assert payload.traceTag == mshr_word.traceTag  # Transport comparison only.
            delivered.append((edge, _response_identity(payload)))

    assert accepted == [(offer_edge, _compack_identity(first))]
    assert delivered == [(out_edge, _compack_identity(first))]
    assert _check_first_packet_read(beats, accepted, delivered, grants, grant_ack) == grant_ack[0]
    await _finish_drain(txrsp_env, txrsp_model, 0)

    if capture == "ack-gap":
        assert out_edge < beats[-1].edge < grant_ack[0]
        # The independent protocol check allows waiting until both beats arrive.
        late_offer = beats[-1].edge + 2
        _check_first_packet_read(beats, [(late_offer, _compack_identity(first))],
                                 [(late_offer + 2, _compack_identity(first))], grants, grant_ack)
        bad_id = (first.home, first.dbid ^ 1, 0x02)
        controls = (
            (beats, [(first.edge - 4, _compack_identity(first))], [(first.edge - 2, _compack_identity(first))],
             "CompAck before matching first beat"),
            (beats, accepted, [(out_edge, bad_id)], "wrong CompAck identity"),
            (beats, accepted, [*delivered, (out_edge + 2, _compack_identity(first))],
             "expected one CompAck per interface"),
            (beats[:1], accepted, delivered, "read incomplete: missing CompData"),
        )
        for altered_beats, altered_in, altered_out, error in controls:
            with pytest.raises(AssertionError, match=error):
                _check_first_packet_read(altered_beats, altered_in, altered_out, grants, grant_ack)

    with capsys.disabled():
        rx = [(beat.edge, beat.data_id) for beat in beats]
        print(f"TXRSP first-packet {capture} RXDAT/DataID={rx} "
              f"accept={accepted} deliver={delivered} D={list(grants)} E={grant_ack}")


def _check_q14_samples(releases, trace):
    for release in releases:
        tick = release.tick
        pre, post, before, after = trace[tick]
        following, _, next_q, _ = trace[tick + 2]
        samples = (
            ("pre", pre, before, release.pre),
            ("post", post, after, release.post),
            ("next", following, next_q, release.next_pre),
        )
        for phase, actual, q, parent in samples:
            assert q == parent.occupancy, (tick, phase, "occupancy")
            assert (actual.mshr_ready, actual.block_mshr, actual.block_sink_b) == parent.control, (
                tick, phase, "control phase",
            )
            # After the edge, the leaf holds that edge's input drive. The
            # parent's producers can already have updated their outputs.
            assert actual.out_valid == parent.out_valid
            if phase != "post":
                assert actual.status == parent.status
                assert (actual.mshr_valid, actual.mshr_payload) == (parent.mshr_valid, parent.mshr_payload)
                assert actual.pipe_valid == parent.pipe_valid
                assert actual.out_ready == parent.out_ready
            if actual.out_valid:
                assert actual.out_payload.txnID == parent.out_txn


def _q14_observation_controls(transactions, trace, ack_tick, release_tick):
    def check(tick_to_break=None, **changes):
        checker = TxrspChecker()
        for offer, expectation in transactions:
            checker.expect(offer, expectation)
        for tick, (pre, post, _, _) in trace.items():
            if tick == tick_to_break:
                pre = replace(pre, **changes)
            checker.observe(pre, pipe_admitted=pre.pipe_valid,
                            expect_mshr=(tick == ack_tick) if pre.mshr_valid else None)
            checker.check_head(post)
        checker.finish()

    check()
    ack_pop = next(tick for tick, (pre, _, _, _) in trace.items()
                   if pre.consumes and pre.out_payload.opcode == 2)
    ack_word = trace[ack_pop][0].out_payload
    quiet_tick = ack_pop + 2
    old_offer, _ = transactions[0]
    release_pre = trace[release_tick][0]
    assert release_pre.consumes and release_pre.out_payload.opcode == 0x01
    wrong_credit = replace(release_pre.out_payload, pCrdType=1)
    with pytest.raises(AssertionError, match=r": wrong fields pCrdType$") as rejected:
        check(release_tick, out_payload=wrong_credit)
    assert str(rejected.value).startswith(
        f"UID {old_offer.uid!r}, pre cycle {release_pre.cycle}, "
    )

    controls = (
        (ack_tick, "without an expectation", {"mshr_uid": ("wrong-uid",)}),
        (release_tick, "MSHR acceptance mismatch", {"mshr_ready": True}),
        (ack_pop, "missing valid for UID", {"out_valid": False}),
        (quiet_tick, "duplicate response", {"out_valid": True, "out_payload": ack_word}),
    )
    for tick, reason, changes in controls:
        with pytest.raises(AssertionError, match=reason):
            check(tick, **changes)



@pytest.mark.scenario("SC-TXRSP-DELIVERY-HOLD-DRAIN", "SC-TXRSP-MSHR-WAIT-NEXT")
@pytest.mark.parametrize("capture", Q14_CAPTURES)
async def test_parent_q14_fifo_release_replay(txrsp_env, txrsp_model, capsys, capture):
    """Reproduce the observed release phases and settle each accepted identity."""
    replay = load_q14(capture)
    beats, grants, grant_ack = replay.read.beats, replay.read.grants, replay.read.grant_ack
    first = beats[0]
    compack, expectation = _parent_compack((capture, "mshr"), home=first.home,
                                           grant_dbid=first.dbid, associated_tags_set=False)
    pipe_entries = {}
    for snoop in replay.snoops:
        assert snoop.offered_txn == snoop.txn and snoop.opcode == 3 and snoop.tag == 1
        assert snoop.address == (0x88012c00 + 256 * len(pipe_entries)) >> 3
        offer, snoop_expected = _parent_snpresp(
            (capture, "pipe", snoop.tick), requester=snoop.requester, home=0, snoop_txn=snoop.txn,
        )
        pipe_entries[snoop.tick] = offer, replace(
            snoop_expected,
            checked_fields=snoop_expected.checked_fields | {"pCrdType"},
            basis=snoop_expected.basis + "; Tables A-1 and A-8: SnpResp PCrdType=0a (zero)",
        )

    transactions = (*pipe_entries.values(), (compack, expectation))
    expected_uids = [offer.uid for offer, _ in transactions]
    ack_tick, = replay.accepted_mshr
    first_release = replay.releases[0].tick
    n = replay.occupancy
    assert len(pipe_entries) == n and n in (14, 15, 16)
    if n == 14:
        assert ack_tick == first_release + 2
    else:
        assert ack_tick > first_release + 2
    assert first.edge < first_release and (ack_tick < beats[-1].edge) == (n == 14)

    trace = {}
    accepted = []
    completed = []
    awaiting = []
    quiet = 0
    txrsp_model.assert_reset()
    await txrsp_env.set_reset(True)
    for captured_input in replay.inputs:
        tick = captured_input.tick
        pipe = pipe_entries[tick][0] if tick in pipe_entries else None
        drive = captured_input.drive(pipe, compack)
        if drive.reset:
            await txrsp_env.cycle(drive, pressure=True)
            continue
        if not trace:
            await txrsp_env.set_reset(False)
            txrsp_model.release_reset()
            _register_parent_history(txrsp_env, txrsp_model, transactions)
        before = len(txrsp_env.pending)
        _, cycle = await _edge(
            txrsp_env, txrsp_model, drive, pressure=True, pipe_admitted=(pipe is not None),
            expect_mshr=(tick == ack_tick) if drive.mshr is not None else None,
        )
        pre, post = cycle.pre, cycle.post
        trace[tick] = pre, post, before, len(txrsp_env.pending)
        if pre.mshr_valid:
            awaiting.append((tick, pre.mshr_uid, pre.mshr_payload))
        if pre.accepts_mshr:
            word = pre.mshr_payload
            accepted.append((tick, _response_identity(word)))
        if cycle.completion is not None:
            completed.append((tick, cycle.completion))
        quiet = quiet + 1 if not (pre.out_valid or post.out_valid or pre.pipe_valid or pre.mshr_valid) else 0

    _check_q14_samples(replay.releases, trace)
    assert awaiting == [(tick, compack.uid, compack.payload)
                        for tick in range(awaiting[0][0], ack_tick + 1, 2)]
    if n == 14:
        wait = trace[awaiting[0][0]][0].coverage_snapshot(
            sampler_snapshot_type, sampler_status_type, occupancy=14)
        release = trace[first_release][0].coverage_snapshot(
            sampler_snapshot_type, sampler_status_type, occupancy=14)
        post = trace[first_release][1].coverage_snapshot(
            sampler_snapshot_type, sampler_status_type, occupancy=13)
        next_edge = trace[ack_tick][0].coverage_snapshot(
            sampler_snapshot_type, sampler_status_type, occupancy=13)
        compared = _MSHR_HANDSHAKE | frozenset({"CP-TXRSP-THRESHOLDS"})
        sampler = TxrspCoverage()
        sampler.sample_wait_recovery(wait, release, post, next_edge, compared=compared)
    assert first.edge < awaiting[0][0] <= first_release
    assert [done.uid for _, done in completed] == expected_uids
    assert [(tick, done.edge.out_payload.txnID) for tick, done in completed] == list(replay.pops)
    first_pop, first_done = completed[0]
    assert first_pop == first_release and first_done.accepted.source == "pipe"
    actual_link_fields = []
    for (_, done), (offer, expected) in zip(completed, transactions, strict=True):
        assert done.accepted.offer == offer and done.fields == expected.checked_fields
        word = done.edge.out_payload
        if isinstance(offer.payload, PipePayload):
            assert done.accepted.source == "pipe" and done.edge.consumes
            assert "pCrdType" in done.fields and word.pCrdType == 0
        assert word.traceTag == offer.payload.traceTag
        actual_link_fields.append((word.tgtID, word.txnID, word.opcode, word.respErr, word.resp, word.traceTag))
    assert actual_link_fields == [response.fields for response in replay.link]
    ack_pop, ack_done = completed[-1]
    ack_word = ack_done.edge.out_payload
    assert ack_done.accepted.source == "mshr"
    if n == 16:
        snp_done = completed[-2][1]
        assert snp_done.accepted.source == "pipe" and snp_done.uid != ack_done.uid
        snp_word = snp_done.edge.out_payload
        assert (snp_word.tgtID, snp_word.txnID, snp_word.opcode) == (0x35, 0x50f, 1)
        assert _response_identity(ack_word) == (2, 0x50f, 2)
    assert _check_first_packet_read(
        beats, accepted, [(ack_pop, (ack_word.tgtID, ack_word.txnID, ack_word.opcode))],
        grants, grant_ack,
    ) == grant_ack[0]
    assert quiet >= 30 and not txrsp_env.pending and not txrsp_model.pending
    await _finish_drain(txrsp_env, txrsp_model, 0)
    _q14_observation_controls(transactions, trace, ack_tick, first_release)

    with capsys.disabled():
        print(f"TXRSP parent replay {capture} Q={n}->{n-1} release={first_release} "
              f"accept={ack_tick} leaf-delivery={ack_pop} CHI-link={replay.link[-1].tick} "
              f"D={[row[0] for row in grants]} E={grant_ack[0]} "
              f"deliveries={len(completed)} quiet={quiet} SnpResp-PCrdType-zero={n} "
              f"negative=UID,early,loss,duplicate,pCrdType field-negative-uid={first_done.uid!r}")
