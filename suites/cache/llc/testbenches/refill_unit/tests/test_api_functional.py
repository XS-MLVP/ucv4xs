"""Basic real-DUT transaction API scenarios for refill_unit (stage 12).

Every node drives the real DUT only through the public ``RefillEnv``
transaction API, marks itself ``@pytest.mark.api`` and references one
registered verification-spec scenario.  Expected values come from the
specification's fixed answers and the independent
``RefillUnitReferenceModel`` (inferred from the staged RTL; no independent
CHI contract was supplied, so no requirement is marked confirmed).
"""

import pytest

from suites.cache.llc.testbenches.refill_unit.env import TASK_FIELDS


def _alloc_fields(**overrides):
    """One legal stash allocation covering every alloc-visible field."""
    fields = dict(
        set=0x1ABC,
        bank=1,
        tag=0x5A5A5A5,
        off=0x15,
        size=4,
        bufID=0xE,
        reqID=0x456,
        replSnp=0,
        snpVec_0=0,
        tgtID=0x321,
        srcID=0x654,
        txnID=0x789,
        dbID=0xABC,
        fwdNID=0x111,
        fwdTxnID=0x222,
        chiOpcode=0x22,
        resp=1,
        fwdState=3,
        pCrdType=7,
        retToSrc=1,
        doNotGoToSD=1,
        expCompAck=1,
        allowRetry=1,
        order=2,
        memAttr_allocate=1,
        memAttr_cacheable=1,
        memAttr_device=0,
        memAttr_ewa=1,
        snpAttr=1,
        state_w_snpRsp=0,
        isWrite=0,
    )
    fields.update(overrides)
    return fields


def _expected_task_for_slot(fields, slot, resp_value):
    """Expected io_task_bits_* for an allocation landing on ``slot``."""
    task = {}
    for name in TASK_FIELDS:
        if name == "refillTask":
            task[name] = 1
        elif name == "bufID":
            task[name] = slot
        elif name == "resp":
            task[name] = resp_value
        else:
            task[name] = fields[name]
    return task


def _refill_rows(snapshot):
    return [
        (item.valid, item.set, item.tag, item.reqID) for item in snapshot.refill
    ]


def _expected_refill_rows(outputs):
    return [
        (item.valid, item.set, item.tag, item.reqID) for item in outputs.refill
    ]


def _valid_mask(snapshot):
    mask = 0
    for index, item in enumerate(snapshot.refill):
        if item.valid:
            mask |= 1 << index
    return mask


def _slot(snapshot, index):
    item = snapshot.refill[index]
    return {
        "valid": item.valid,
        "set": item.set,
        "tag": item.tag,
        "reqID": item.reqID,
    }


def _compare_snapshot(refill_unit_env, expected, actual, name):
    refill_unit_env.compare(
        expected=expected.to_dict(),
        actual=actual.to_dict(),
        name=name,
    )


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-FIELDS")
async def test_api_basic_refill_transaction(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """One full allocation -> data -> issue -> read -> reuse transaction."""
    await refill_unit_env.reset()
    refill_unit_reference_model.async_reset()

    fields = _alloc_fields()
    beat0 = (1 << 255) | 0x00A1
    beat1 = (1 << 254) | 0x005B
    txn = fields["reqID"]

    alloc = await refill_unit_env.send_alloc(**fields)
    assert alloc.accepted is True
    assert alloc.accepted_channels == ("alloc",)
    expected_after_alloc = refill_unit_reference_model.step(alloc=fields)
    _compare_snapshot(refill_unit_env, expected_after_alloc, alloc.response, "refill.api.basic.alloc")
    refill_unit_env.check_ut(
        "M-ALLOC-FIELDS-INFO",
        expected=_expected_refill_rows(expected_after_alloc),
        actual=_refill_rows(alloc.response),
    )

    first_beat_fields = dict(txnID=txn, opcode=0, resp=0, srcID=fields["srcID"], dataID=1, data=beat0)
    first_beat = await refill_unit_env.send_resp_data(**first_beat_fields)
    assert first_beat.accepted is True
    expected_after_beat0 = refill_unit_reference_model.step(resp_data=first_beat_fields)
    _compare_snapshot(refill_unit_env, expected_after_beat0, first_beat.response, "refill.api.basic.beat0")

    second_beat_fields = dict(txnID=txn, opcode=0, resp=0, srcID=fields["srcID"], dataID=2, data=beat1)
    second_beat = await refill_unit_env.send_resp_data(**second_beat_fields)
    assert second_beat.accepted is True
    expected_after_beat1 = refill_unit_reference_model.step(resp_data=second_beat_fields)
    _compare_snapshot(refill_unit_env, expected_after_beat1, second_beat.response, "refill.api.basic.beat1")
    refill_unit_env.check_ut(
        "M-ALLOC-FIELDS-INIT",
        expected={"single_beat_task_valid": 0, "two_beat_task_valid": 1},
        actual={
            "single_beat_task_valid": first_beat.response.task_valid,
            "two_beat_task_valid": second_beat.response.task_valid,
        },
    )

    expected_task = _expected_task_for_slot(fields, 0, 0)
    refill_unit_env.check_ut(
        "M-ALLOC-FIELDS-TASK",
        expected={
            "task_valid": 1,
            "task": expected_task,
            "data0": beat0,
            "data1": beat1,
        },
        actual={
            "task_valid": second_beat.response.task_valid,
            "task": dict(second_beat.response.task),
            "data0": second_beat.response.data0,
            "data1": second_beat.response.data1,
        },
    )

    refill_unit_env.expect_task(txn)
    task = await refill_unit_env.wait_task(accept=True, timeout_cycles=8)
    expected_after_handshake = refill_unit_reference_model.step(task_ready=1)
    assert task.valid == 1
    assert task.ready == 1
    assert task.accepted is True
    assert task.reqID == txn
    assert task.bufID == 0
    assert dict(task.task) == expected_task
    assert refill_unit_env.outstanding == ()
    _compare_snapshot(
        refill_unit_env, expected_after_handshake, task.after, "refill.api.basic.after_handshake"
    )

    read = await refill_unit_env.send_read(0)
    assert read.accepted is True
    expected_after_read = refill_unit_reference_model.step(read=0)
    _compare_snapshot(refill_unit_env, expected_after_read, read.response, "refill.api.basic.read")
    assert read.response.refill[0].valid == 0
    assert read.response.data0 == beat0
    assert read.response.data1 == beat1

    reuse_fields = _alloc_fields(
        set=0x0F0F, tag=0x00AA55, reqID=0x777, bufID=0x3, resp=0
    )
    reuse = await refill_unit_env.send_alloc(**reuse_fields)
    expected_after_reuse = refill_unit_reference_model.step(alloc=reuse_fields)
    _compare_snapshot(refill_unit_env, expected_after_reuse, reuse.response, "refill.api.basic.reuse.alloc")
    assert reuse.response.refill[0].valid == 1
    assert (
        reuse.response.refill[0].set,
        reuse.response.refill[0].tag,
        reuse.response.refill[0].reqID,
    ) == (reuse_fields["set"], reuse_fields["tag"], reuse_fields["reqID"])

    reuse_read = await refill_unit_env.send_read(0)
    expected_after_reuse_read = refill_unit_reference_model.step(read=0)
    _compare_snapshot(
        refill_unit_env, expected_after_reuse_read, reuse_read.response, "refill.api.basic.reuse.read"
    )
    refill_unit_env.check_ut(
        "M-ALLOC-FIELDS-DATA-KEEP",
        expected={"valid": 0, "data0": beat0, "data1": beat1},
        actual={
            "valid": reuse_read.response.refill[0].valid,
            "data0": reuse_read.response.data0,
            "data1": reuse_read.response.data1,
        },
    )

    report = await refill_unit_env.finish(observe_cycles=2, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()
    expected_finish = None
    for _ in range(2):
        expected_finish = refill_unit_reference_model.step()
    _compare_snapshot(refill_unit_env, expected_finish, report.current, "refill.api.basic.finish")


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-PLACE-FREE")
async def test_api_alloc_placement_and_reuse(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Empty, partial and middle-release reuse all pick the lowest free slot."""
    await refill_unit_env.reset()
    refill_unit_reference_model.async_reset()

    requests = [
        dict(set=0x0111, tag=0x1111111, reqID=0x101),
        dict(set=0x0222, tag=0x2222222, reqID=0x202),
        dict(set=0x0333, tag=0x3333333, reqID=0x303),
    ]
    snapshots = []
    for request in requests:
        result = await refill_unit_env.send_alloc(**request)
        assert result.accepted is True
        expected = refill_unit_reference_model.step(alloc=request)
        _compare_snapshot(refill_unit_env, expected, result.response, "refill.api.place.alloc")
        snapshots.append(result.response)

    refill_unit_env.check_ut(
        "M-ALLOC-PLACE-EMPTY",
        expected={
            "valid_mask": 0b001,
            "slot0": {"valid": 1, "set": 0x0111, "tag": 0x1111111, "reqID": 0x101},
        },
        actual={"valid_mask": _valid_mask(snapshots[0]), "slot0": _slot(snapshots[0], 0)},
    )
    refill_unit_env.check_ut(
        "M-ALLOC-PLACE-LOW",
        expected={"valid_mask": 0b111},
        actual={"valid_mask": _valid_mask(snapshots[2])},
    )

    released = await refill_unit_env.send_read(1)
    expected_after_release = refill_unit_reference_model.step(read=1)
    _compare_snapshot(refill_unit_env, expected_after_release, released.response, "refill.api.place.read")
    assert released.response.refill[1].valid == 0
    assert _valid_mask(released.response) == 0b101

    fourth = dict(set=0x0444, tag=0x4444444, reqID=0x404)
    reused = await refill_unit_env.send_alloc(**fourth)
    expected_after_reuse = refill_unit_reference_model.step(alloc=fourth)
    _compare_snapshot(refill_unit_env, expected_after_reuse, reused.response, "refill.api.place.reuse")
    refill_unit_env.check_ut(
        "M-ALLOC-PLACE-REUSE",
        expected={
            "valid_mask": 0b111,
            "slot1": {"valid": 1, "set": 0x0444, "tag": 0x4444444, "reqID": 0x404},
        },
        actual={"valid_mask": _valid_mask(reused.response), "slot1": _slot(reused.response, 1)},
    )

    report = await refill_unit_env.finish(observe_cycles=2, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-PLACE-FREE")
async def test_api_reuse_all_slots_and_same_bufid_realloc(
    refill_unit_env, refill_unit_reference_model, refill_unit_ut_check
):
    """Release and reuse every physical slot, including an in-range alloc bufID."""
    await refill_unit_env.reset()
    refill_unit_reference_model.async_reset()

    for index in range(16):
        request = dict(
            set=0x1000 + index,
            tag=0x10000 + index,
            reqID=0x600 + index,
            bufID=(index + 1) & 0xF,
        )
        result = await refill_unit_env.send_alloc(**request)
        expected = refill_unit_reference_model.step(alloc=request)
        _compare_snapshot(refill_unit_env, expected, result.response, f"refill.api.reuse.fill[{index}]")
        assert result.response.refill[index].valid == 1

    for index in range(16):
        released = await refill_unit_env.send_read(index)
        expected = refill_unit_reference_model.step(read=index)
        _compare_snapshot(
            refill_unit_env, expected, released.response, f"refill.api.reuse.read[{index}]"
        )
        request = dict(
            set=0x1800 + index,
            tag=0x20000 + index,
            reqID=0x700 + index,
            bufID=index if index == 15 else (index + 1) & 0xF,
        )
        reused = await refill_unit_env.send_alloc(**request)
        expected = refill_unit_reference_model.step(alloc=request)
        _compare_snapshot(
            refill_unit_env, expected, reused.response, f"refill.api.reuse.alloc[{index}]"
        )
        assert reused.response.refill[index].valid == 1
        assert reused.response.refill[index].reqID == request["reqID"]

    reuse_req = 0x700 + 15
    task_offer = None
    for data_id, data in ((1, (1 << 255) | 0x701), (2, (1 << 254) | 0x702)):
        beat_fields = dict(
            txnID=reuse_req,
            opcode=0,
            resp=0,
            srcID=0,
            dataID=data_id,
            data=data,
        )
        beat = await refill_unit_env.send_resp_data(**beat_fields)
        expected = refill_unit_reference_model.step(resp_data=beat_fields)
        _compare_snapshot(refill_unit_env, expected, beat.response, "refill.api.reuse.rebeat")
        task_offer = beat.response

    assert task_offer is not None
    assert task_offer.task_valid == 1
    assert task_offer.task["bufID"] == 15
    assert task_offer.task["refillTask"] == 1
    accepted = await refill_unit_env.send_cycle(task_ready=1)
    expected = refill_unit_reference_model.step(task_ready=1)
    _compare_snapshot(refill_unit_env, expected, accepted.response, "refill.api.reuse.accept")

    report = await refill_unit_env.finish(observe_cycles=2, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("S-RESET-ASYNC")
async def test_api_async_reset_clears_state_and_holds(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Async reset asserted between edges clears all state immediately and holds."""
    await refill_unit_env.reset()
    refill_unit_reference_model.async_reset()

    alloc_a = _alloc_fields(reqID=0x401, set=0x0A00, tag=0x0AAA00)
    alloc_b = _alloc_fields(reqID=0x402, set=0x0B00, tag=0x0BBB00)
    beat0 = (1 << 200) | 0xA5
    beat1 = (1 << 199) | 0x5A

    alloc_result = await refill_unit_env.send_alloc(**alloc_a)
    expected = refill_unit_reference_model.step(alloc=alloc_a)
    _compare_snapshot(refill_unit_env, expected, alloc_result.response, "refill.api.reset.alloc_a")

    alloc_result = await refill_unit_env.send_alloc(**alloc_b)
    expected = refill_unit_reference_model.step(alloc=alloc_b)
    _compare_snapshot(refill_unit_env, expected, alloc_result.response, "refill.api.reset.alloc_b")

    for req_id, data_id, data in (
        (alloc_a["reqID"], 1, beat0),
        (alloc_a["reqID"], 2, beat1),
        (alloc_b["reqID"], 1, beat0 ^ 0xFF),
        (alloc_b["reqID"], 2, beat1 ^ 0xAA),
    ):
        beat_fields = dict(txnID=req_id, opcode=0, resp=0, srcID=0, dataID=data_id, data=data)
        beat_result = await refill_unit_env.send_resp_data(**beat_fields)
        expected = refill_unit_reference_model.step(resp_data=beat_fields)
        _compare_snapshot(refill_unit_env, expected, beat_result.response, "refill.api.reset.beat")

    first_task = await refill_unit_env.wait_task(accept=True, timeout_cycles=4)
    expected = refill_unit_reference_model.step(task_ready=1)
    assert first_task.accepted is True
    _compare_snapshot(refill_unit_env, expected, first_task.after, "refill.api.reset.first_task")

    probe = {
        "io_alloc_valid": 1,
        "io_alloc_bits_task_set": 0x1DEF,
        "io_alloc_bits_task_tag": 0x0BAD,
        "io_alloc_bits_task_reqID": 0x777,
        "io_respData_valid": 1,
        "io_respData_bits_txnID": alloc_a["reqID"],
        "io_respData_bits_dataID": 1,
        "io_respData_bits_data_data": 0x1234,
    }
    observation = await refill_unit_env.reset(hold_cycles=2, probe=probe)
    refill_unit_reference_model.async_reset()
    expected_zero = refill_unit_reference_model.observe()
    zero_view = {
        "task_valid": 0,
        "task_zero": True,
        "data0": 0,
        "data1": 0,
        "refill_valid_mask": 0,
        "refill_fields_zero": True,
    }

    _compare_snapshot(refill_unit_env, expected_zero, observation.immediate, "refill.api.reset.immediate")
    refill_unit_env.check_ut(
        "M-RESET-ASYNC",
        expected=zero_view,
        actual={
            "task_valid": observation.immediate.task_valid,
            "task_zero": not any(observation.immediate.task.values()),
            "data0": observation.immediate.data0,
            "data1": observation.immediate.data1,
            "refill_valid_mask": _valid_mask(observation.immediate),
            "refill_fields_zero": all(
                item.set == 0 and item.tag == 0 and item.reqID == 0
                for item in observation.immediate.refill
            ),
        },
    )

    for index, held in enumerate(observation.held):
        expected_held = refill_unit_reference_model.step(reset=1)
        _compare_snapshot(refill_unit_env, expected_held, held, f"refill.api.reset.held[{index}]")
        refill_unit_env.check_ut(
            "M-RESET-HOLD",
            expected={
                "task_valid": 0,
                "data0": 0,
                "data1": 0,
                "refill_valid_mask": 0,
                "alloc_set_visible": False,
                "refill_txn_visible": False,
            },
            actual={
                "task_valid": held.task_valid,
                "data0": held.data0,
                "data1": held.data1,
                "refill_valid_mask": _valid_mask(held),
                "alloc_set_visible": any(
                    item.set == 0x1DEF for item in held.refill
                ),
                "refill_txn_visible": any(
                    item.reqID == 0x777 for item in held.refill
                ),
            },
        )

    expected_released = refill_unit_reference_model.observe()
    _compare_snapshot(refill_unit_env, expected_released, observation.released, "refill.api.reset.released")

    for _ in range(2):
        idle = await refill_unit_env.idle(1, task_ready=0)
        expected = refill_unit_reference_model.step()
        _compare_snapshot(refill_unit_env, expected, idle, "refill.api.reset.after_release_idle")
        assert _valid_mask(idle) == 0
        assert idle.task_valid == 0

    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("S-RESET-RELEASE")
async def test_api_reset_release_accepts_first_alloc(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Probe writes are ignored under held reset; release accepts on the next edge."""
    await refill_unit_env.reset()
    refill_unit_reference_model.async_reset()

    probe = {
        "io_alloc_valid": 1,
        "io_alloc_bits_task_set": 0x1555,
        "io_alloc_bits_task_tag": 0x0F00D,
        "io_alloc_bits_task_reqID": 0x666,
        "io_respData_valid": 1,
        "io_respData_bits_txnID": 0x555,
        "io_respData_bits_dataID": 1,
        "io_respData_bits_data_data": 0x55AA,
    }
    observation = await refill_unit_env.reset(hold_cycles=2, probe=probe)
    refill_unit_reference_model.async_reset()
    expected_zero = refill_unit_reference_model.observe()
    _compare_snapshot(refill_unit_env, expected_zero, observation.immediate, "refill.api.release.immediate")
    for index, held in enumerate(observation.held):
        expected_held = refill_unit_reference_model.step(reset=1)
        _compare_snapshot(refill_unit_env, expected_held, held, f"refill.api.release.held[{index}]")
        assert _valid_mask(held) == 0
    _compare_snapshot(
        refill_unit_env, refill_unit_reference_model.observe(), observation.released, "refill.api.release.released"
    )

    fields = _alloc_fields(reqID=0x5A5, set=0x1357, tag=0x2468ACE, bufID=0x9)
    alloc = await refill_unit_env.send_alloc(**fields)
    expected_after_alloc = refill_unit_reference_model.step(alloc=fields)
    _compare_snapshot(refill_unit_env, expected_after_alloc, alloc.response, "refill.api.release.alloc")
    assert alloc.accepted is True
    refill_unit_env.check_ut(
        "M-RESET-RELEASE",
        expected={
            "valid_mask": 0b1,
            "slot0": {"valid": 1, "set": 0x1357, "tag": 0x2468ACE, "reqID": 0x5A5},
            "task_valid": 0,
        },
        actual={
            "valid_mask": _valid_mask(alloc.response),
            "slot0": _slot(alloc.response, 0),
            "task_valid": alloc.response.task_valid,
        },
    )

    report = await refill_unit_env.finish(observe_cycles=2, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("S-ISSUE-ONCE")
async def test_api_task_handshake_once_and_realloc(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """ready=0 holds a single task, handshake sets s_refill, realloc reissues."""
    await refill_unit_env.reset()
    refill_unit_reference_model.async_reset()

    fields = _alloc_fields(reqID=0x511, set=0x0ACE, tag=0x0BEEF)
    beat0 = (1 << 255) | 0x11
    beat1 = (1 << 254) | 0x22

    alloc = await refill_unit_env.send_alloc(**fields)
    expected = refill_unit_reference_model.step(alloc=fields)
    _compare_snapshot(refill_unit_env, expected, alloc.response, "refill.api.once.alloc")

    for data_id, data in ((1, beat0), (2, beat1)):
        beat_fields = dict(txnID=fields["reqID"], opcode=0, resp=0, srcID=0, dataID=data_id, data=data)
        beat = await refill_unit_env.send_resp_data(**beat_fields)
        expected = refill_unit_reference_model.step(resp_data=beat_fields)
        _compare_snapshot(refill_unit_env, expected, beat.response, "refill.api.once.beat")
    assert beat.response.task_valid == 1

    refill_unit_env.expect_task(fields["reqID"])
    observed = await refill_unit_env.wait_task(accept=False, timeout_cycles=0)
    assert observed.valid == 1
    assert observed.accepted is False
    assert observed.reqID == fields["reqID"]
    assert refill_unit_env.outstanding == ()
    assert observed.resolved_obligations == (f"task:{fields['reqID']}",)

    held_snapshot = None
    for _ in range(2):
        held_snapshot = await refill_unit_env.idle(1, task_ready=0)
        expected = refill_unit_reference_model.step()
        _compare_snapshot(refill_unit_env, expected, held_snapshot, "refill.api.once.ready0")
        assert held_snapshot.task_valid == 1
        assert held_snapshot.task["bufID"] == 0
    refill_unit_env.check_ut(
        "M-ISSUE-ONCE-READY0",
        expected={"task_valid": 1, "bufID": 0, "reqID": fields["reqID"]},
        actual={
            "task_valid": held_snapshot.task_valid,
            "bufID": held_snapshot.task["bufID"],
            "reqID": held_snapshot.task["reqID"],
        },
    )

    grants = {0: 0, 1: 0}
    handshake = await refill_unit_env.wait_task(accept=True, timeout_cycles=0)
    expected = refill_unit_reference_model.step(task_ready=1)
    assert handshake.accepted is True
    assert handshake.reqID == fields["reqID"]
    assert handshake.bufID == 0
    assert handshake.after.task_valid == 0
    grants[handshake.bufID] += 1
    _compare_snapshot(refill_unit_env, expected, handshake.after, "refill.api.once.handshake")
    refill_unit_env.check_ut(
        "M-ISSUE-ONCE-HANDSHAKE",
        expected={"offered_task_valid": 1, "after_task_valid": 0},
        actual={
            "offered_task_valid": handshake.valid,
            "after_task_valid": handshake.after.task_valid,
        },
    )

    for _ in range(2):
        after_handshake = await refill_unit_env.idle(1, task_ready=0)
        expected = refill_unit_reference_model.step()
        _compare_snapshot(refill_unit_env, expected, after_handshake, "refill.api.once.after_handshake")
        assert after_handshake.task_valid == 0

    read = await refill_unit_env.send_read(0)
    expected = refill_unit_reference_model.step(read=0)
    _compare_snapshot(refill_unit_env, expected, read.response, "refill.api.once.read")
    assert read.response.refill[0].valid == 0

    reuse_fields = _alloc_fields(reqID=0x522, set=0x0BEE, tag=0x0CAFE)
    reuse = await refill_unit_env.send_alloc(**reuse_fields)
    expected = refill_unit_reference_model.step(alloc=reuse_fields)
    _compare_snapshot(refill_unit_env, expected, reuse.response, "refill.api.once.realloc")
    assert reuse.response.refill[0].valid == 1

    for data_id, data in ((1, beat0), (2, beat1)):
        beat_fields = dict(txnID=reuse_fields["reqID"], opcode=0, resp=0, srcID=0, dataID=data_id, data=data)
        beat = await refill_unit_env.send_resp_data(**beat_fields)
        expected = refill_unit_reference_model.step(resp_data=beat_fields)
        _compare_snapshot(refill_unit_env, expected, beat.response, "refill.api.once.rebeat")

    refill_unit_env.expect_task(reuse_fields["reqID"])
    second = await refill_unit_env.wait_task(accept=True, timeout_cycles=0)
    expected = refill_unit_reference_model.step(task_ready=1)
    assert second.accepted is True
    assert second.reqID == reuse_fields["reqID"]
    assert second.bufID == 0
    grants[second.bufID] += 1
    _compare_snapshot(refill_unit_env, expected, second.after, "refill.api.once.second_handshake")
    refill_unit_env.check_ut(
        "M-ISSUE-ONCE-REALLOC",
        expected={"task_valid": 1, "bufID": 0, "reqID": reuse_fields["reqID"]},
        actual={
            "task_valid": second.offered.task_valid,
            "bufID": second.task["bufID"],
            "reqID": second.task["reqID"],
        },
    )
    refill_unit_env.check_ut(
        "M-ISSUE-ONCE-COUNT",
        expected={"buf0_grants": 2, "buf1_grants": 0},
        actual={"buf0_grants": grants[0], "buf1_grants": grants[1]},
    )

    report = await refill_unit_env.finish(observe_cycles=2, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("S-DATA-RN")
async def test_api_rn_beat_selection_and_resp(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """dataID[1] selects the beat, dataID[0] is ignored and resp is captured."""
    await refill_unit_env.reset()
    refill_unit_reference_model.async_reset()

    fields = _alloc_fields(reqID=0x611, set=0x0D00, tag=0x0D00D, isWrite=0)
    beat0 = (1 << 255) | 0x00C3
    beat1 = (1 << 254) | 0x003C

    alloc = await refill_unit_env.send_alloc(**fields)
    expected = refill_unit_reference_model.step(alloc=fields)
    _compare_snapshot(refill_unit_env, expected, alloc.response, "refill.api.rn.alloc")

    beat0_fields = dict(txnID=0x611, opcode=0, resp=2, srcID=0, dataID=1, data=beat0)
    first = await refill_unit_env.send_resp_data(**beat0_fields)
    expected = refill_unit_reference_model.step(resp_data=beat0_fields)
    _compare_snapshot(refill_unit_env, expected, first.response, "refill.api.rn.beat0")
    assert first.response.task_valid == 0

    beat1_fields = dict(txnID=0x611, opcode=0, resp=3, srcID=0, dataID=2, data=beat1)
    second = await refill_unit_env.send_resp_data(**beat1_fields)
    expected = refill_unit_reference_model.step(resp_data=beat1_fields)
    _compare_snapshot(refill_unit_env, expected, second.response, "refill.api.rn.beat1")
    refill_unit_env.check_ut(
        "M-DATA-RN-COMPLETE",
        expected={"single_beat_task_valid": 0, "two_beat_task_valid": 1},
        actual={
            "single_beat_task_valid": first.response.task_valid,
            "two_beat_task_valid": second.response.task_valid,
        },
    )
    refill_unit_env.check_ut(
        "M-DATA-RN-BEAT",
        expected={"data0": beat0, "data1": beat1},
        actual={"data0": second.response.data0, "data1": second.response.data1},
    )
    refill_unit_env.check_ut(
        "M-DATA-RN-RESP",
        expected={"task_resp": 3, "valid": 1},
        actual={
            "task_resp": second.response.task["resp"],
            "valid": second.response.refill[0].valid,
        },
    )

    read = await refill_unit_env.send_read(0)
    expected = refill_unit_reference_model.step(read=0)
    _compare_snapshot(refill_unit_env, expected, read.response, "refill.api.rn.read")
    assert read.response.data0 == beat0
    assert read.response.data1 == beat1
    assert read.response.refill[0].valid == 0

    report = await refill_unit_env.finish(observe_cycles=2, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("S-DATA-SN")
async def test_api_sn_resp_data_capture(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """A stash buffer captures two snoop response beats and exposes resp."""
    await refill_unit_env.reset()
    refill_unit_reference_model.async_reset()

    fields = _alloc_fields(reqID=0x711, set=0x0E00, tag=0x0E00E, chiOpcode=0x22)
    beat0 = (1 << 250) | 0x0F0F
    beat1 = (1 << 249) | 0x00FF

    alloc = await refill_unit_env.send_alloc(**fields)
    expected = refill_unit_reference_model.step(alloc=fields)
    _compare_snapshot(refill_unit_env, expected, alloc.response, "refill.api.sn.alloc")

    beat0_fields = dict(txnID=0x711, opcode=0, resp=5, srcID=0, dataID=1, data=beat0)
    first = await refill_unit_env.send_sn_resp_data(**beat0_fields)
    expected = refill_unit_reference_model.step(sn_resp_data=beat0_fields)
    _compare_snapshot(refill_unit_env, expected, first.response, "refill.api.sn.beat0")
    assert first.response.task_valid == 0

    beat1_fields = dict(txnID=0x711, opcode=0, resp=5, srcID=0, dataID=2, data=beat1)
    second = await refill_unit_env.send_sn_resp_data(**beat1_fields)
    expected = refill_unit_reference_model.step(sn_resp_data=beat1_fields)
    _compare_snapshot(refill_unit_env, expected, second.response, "refill.api.sn.beat1")
    refill_unit_env.check_ut(
        "M-DATA-SN-CAPTURE",
        expected={"task_valid": 1, "valid": 1, "task_resp": 5, "data0": beat0, "data1": beat1},
        actual={
            "task_valid": second.response.task_valid,
            "valid": second.response.refill[0].valid,
            "task_resp": second.response.task["resp"],
            "data0": second.response.data0,
            "data1": second.response.data1,
        },
    )

    read = await refill_unit_env.send_read(0)
    expected = refill_unit_reference_model.step(read=0)
    _compare_snapshot(refill_unit_env, expected, read.response, "refill.api.sn.read")
    assert read.response.data0 == beat0
    assert read.response.data1 == beat1

    report = await refill_unit_env.finish(observe_cycles=2, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


@pytest.mark.api
@pytest.mark.scenario("S-DATA-BYPASS")
async def test_api_bypass_capture(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Two bypass channels on the same txn write both beats without release."""
    await refill_unit_env.reset()
    refill_unit_reference_model.async_reset()

    fields = _alloc_fields(reqID=0x811, set=0x0F00, tag=0x0F00F, isWrite=1)
    beat0 = (1 << 255) | 0x1357
    beat1 = (1 << 254) | 0x2468

    alloc = await refill_unit_env.send_alloc(**fields)
    expected = refill_unit_reference_model.step(alloc=fields)
    _compare_snapshot(refill_unit_env, expected, alloc.response, "refill.api.bypass.alloc")

    bypass = {
        "ch0": {"txnID": 0x811, "data": beat0},
        "ch1": {"txnID": 0x811, "data": beat1},
    }
    result = await refill_unit_env.send_bypass(ch0=bypass["ch0"], ch1=bypass["ch1"])
    expected = refill_unit_reference_model.step(bypass=bypass)
    assert result.accepted is True
    assert result.accepted_channels == ("bypass.ch0", "bypass.ch1")
    _compare_snapshot(refill_unit_env, expected, result.response, "refill.api.bypass.both")
    refill_unit_env.check_ut(
        "M-DATA-BYPASS-BOTH",
        expected={"data0": beat0, "data1": beat1, "task_valid": 1, "valid": 1},
        actual={
            "data0": result.response.data0,
            "data1": result.response.data1,
            "task_valid": result.response.task_valid,
            "valid": result.response.refill[0].valid,
        },
    )
    refill_unit_env.check_ut(
        "M-DATA-BYPASS-RESP",
        expected={"task_resp": 0},
        actual={"task_resp": result.response.task["resp"]},
    )
    refill_unit_env.check_ut(
        "M-DATA-BYPASS-NORELEASE",
        expected={"valid": 1},
        actual={"valid": result.response.refill[0].valid},
    )

    held = await refill_unit_env.idle(1, task_ready=0)
    expected = refill_unit_reference_model.step()
    _compare_snapshot(refill_unit_env, expected, held, "refill.api.bypass.held")
    assert held.task_valid == 1
    assert held.refill[0].valid == 1

    handshake = await refill_unit_env.wait_task(accept=True, timeout_cycles=0)
    expected = refill_unit_reference_model.step(task_ready=1)
    assert handshake.accepted is True
    assert handshake.reqID == 0x811
    assert handshake.after.task_valid == 0
    _compare_snapshot(refill_unit_env, expected, handshake.after, "refill.api.bypass.handshake")

    report = await refill_unit_env.finish(observe_cycles=2, require_no_task=True)
    assert report.finished is True
    assert report.outstanding == ()


async def _run_snoop_phase(
    refill_unit_env, refill_unit_reference_model, refill_unit_ut_check, *, req_id, set_value, tag_value,
    repl_snp, snoop_opcode, snoop_src_id, second_snoop=None,
):
    """Reset, allocate one buffer, apply one (or two) pure io_resp snoops."""
    await refill_unit_env.reset()
    refill_unit_reference_model.async_reset()

    fields = _alloc_fields(
        reqID=req_id,
        set=set_value,
        tag=tag_value,
        snpVec_0=1,
        replSnp=repl_snp,
        state_w_snpRsp=0,
        chiOpcode=0x22,
    )
    alloc = await refill_unit_env.send_alloc(**fields)
    expected = refill_unit_reference_model.step(alloc=fields)
    _compare_snapshot(refill_unit_env, expected, alloc.response, "refill.api.snoop.alloc")

    snoop_fields = dict(txnID=req_id, opcode=snoop_opcode, srcID=snoop_src_id)
    first = await refill_unit_env.send_resp(**snoop_fields)
    expected = refill_unit_reference_model.step(resp=snoop_fields)
    _compare_snapshot(refill_unit_env, expected, first.response, "refill.api.snoop.resp")

    if second_snoop is not None:
        second_fields = dict(
            txnID=req_id,
            opcode=second_snoop[0],
            srcID=second_snoop[1],
        )
        second = await refill_unit_env.send_resp(**second_fields)
        expected = refill_unit_reference_model.step(resp=second_fields)
        _compare_snapshot(refill_unit_env, expected, second.response, "refill.api.snoop.resp2")

    beat0 = (1 << 255) | 0x7777
    beat1 = (1 << 254) | 0x8888
    for data_id, data in ((1, beat0), (2, beat1)):
        beat_fields = dict(txnID=req_id, opcode=0, resp=0, srcID=0, dataID=data_id, data=data)
        beat = await refill_unit_env.send_resp_data(**beat_fields)
        expected = refill_unit_reference_model.step(resp_data=beat_fields)
        _compare_snapshot(refill_unit_env, expected, beat.response, "refill.api.snoop.beat")
    return beat.response


@pytest.mark.api
@pytest.mark.scenario("S-SNOOP-UPD-PATHS")
async def test_api_snoop_resp_updates_snpvec(refill_unit_env, refill_unit_reference_model, refill_unit_ut_check):
    """Pure io_resp snoop updates depend on opcode==1 and srcID non-zero."""
    # srcID == 0 clears the old snpVec bit.
    response = await _run_snoop_phase(
        refill_unit_env,
        refill_unit_reference_model,
        refill_unit_ut_check,
        req_id=0x911,
        set_value=0x0A11,
        tag_value=0x0A11A,
        repl_snp=0,
        snoop_opcode=1,
        snoop_src_id=0,
    )
    refill_unit_env.check_ut(
        "M-SNOOP-UPD-RESP",
        expected={"task_valid": 1, "snpVec_0": 0},
        actual={
            "task_valid": response.task_valid,
            "snpVec_0": response.task["snpVec_0"],
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=False)
    assert report.finished is True

    # Non-zero srcID keeps the old snpVec bit.
    response = await _run_snoop_phase(
        refill_unit_env,
        refill_unit_reference_model,
        refill_unit_ut_check,
        req_id=0x912,
        set_value=0x0A12,
        tag_value=0x0A12A,
        repl_snp=0,
        snoop_opcode=1,
        snoop_src_id=0x55,
    )
    refill_unit_env.check_ut(
        "M-SNOOP-UPD-RESP",
        expected={"task_valid": 1, "snpVec_0": 1},
        actual={
            "task_valid": response.task_valid,
            "snpVec_0": response.task["snpVec_0"],
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=False)
    assert report.finished is True

    # opcode != 1 must not update snpVec.
    response = await _run_snoop_phase(
        refill_unit_env,
        refill_unit_reference_model,
        refill_unit_ut_check,
        req_id=0x913,
        set_value=0x0A13,
        tag_value=0x0A13A,
        repl_snp=0,
        snoop_opcode=0,
        snoop_src_id=0,
    )
    refill_unit_env.check_ut(
        "M-SNOOP-UPD-OPCODE",
        expected={"task_valid": 1, "snpVec_0": 1},
        actual={
            "task_valid": response.task_valid,
            "snpVec_0": response.task["snpVec_0"],
        },
    )
    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=False)
    assert report.finished is True

    # replSnp=1 turns w_snpRsp into an indirect eligibility observation.
    await refill_unit_env.reset()
    refill_unit_reference_model.async_reset()
    fields = _alloc_fields(
        reqID=0x914,
        set=0x0A14,
        tag=0x0A14A,
        snpVec_0=1,
        replSnp=1,
        state_w_snpRsp=0,
        chiOpcode=0x22,
    )
    alloc = await refill_unit_env.send_alloc(**fields)
    expected = refill_unit_reference_model.step(alloc=fields)
    _compare_snapshot(refill_unit_env, expected, alloc.response, "refill.api.snoop.repl.alloc")

    keep_fields = dict(txnID=0x914, opcode=1, srcID=0x55)
    keep = await refill_unit_env.send_resp(**keep_fields)
    expected = refill_unit_reference_model.step(resp=keep_fields)
    _compare_snapshot(refill_unit_env, expected, keep.response, "refill.api.snoop.repl.keep")

    for data_id, data in ((1, 0x1111), (2, 0x2222)):
        beat_fields = dict(txnID=0x914, opcode=0, resp=0, srcID=0, dataID=data_id, data=data)
        beat = await refill_unit_env.send_resp_data(**beat_fields)
        expected = refill_unit_reference_model.step(resp_data=beat_fields)
        _compare_snapshot(refill_unit_env, expected, beat.response, "refill.api.snoop.repl.beat")
    blocked_task_valid = beat.response.task_valid
    assert blocked_task_valid == 0

    clear_fields = dict(txnID=0x914, opcode=1, srcID=0)
    cleared = await refill_unit_env.send_resp(**clear_fields)
    expected = refill_unit_reference_model.step(resp=clear_fields)
    _compare_snapshot(refill_unit_env, expected, cleared.response, "refill.api.snoop.repl.clear")
    refill_unit_env.check_ut(
        "M-SNOOP-UPD-WSNPRSP",
        expected={"blocked_task_valid": 0, "eligible_task_valid": 1, "snpVec_0": 0},
        actual={
            "blocked_task_valid": blocked_task_valid,
            "eligible_task_valid": cleared.response.task_valid,
            "snpVec_0": cleared.response.task["snpVec_0"],
        },
    )

    report = await refill_unit_env.finish(observe_cycles=1, require_no_task=False)
    assert report.finished is True
