"""Reproducible constrained-random real-DUT scenario tests (stage 17).

Every test draws legal stimulus from ``random.Random(seed)`` where ``seed`` is
the task seed read from pytest's ``toffee_ut_seed`` option -- the same value
the root ``native_dut`` fixture passes to Verilator as
``+verilator+seed+<seed>`` and records as ``toffee_ut_seed``.  Each cycle is
compared against the independent ``ResponseUnitModel`` through
``env.compare_snapshot`` (the same ``ut_check`` path used by the directed
scenario tests).  Draws are printed so a failing case can be reproduced from
the seed alone.

The tests only drive legal inputs in the modelled domain: unique in-flight
``reqID`` values, legal opcode encodings, ordered data beats and no
stability/cancellation obligations that are still OPEN.
"""

from __future__ import annotations

import os

from random import Random

import pytest

from suites.cache.llc.dut.response_unit import libUT_ResponseUnitDut as _native_swig
from suites.cache.llc.testbenches.response_unit.env import (
    CycleInputs,
    ReadyLevels,
    RespInfoOut,
    ResponseUnitModel,
    Task,
    TxdatOut,
    TxrspOut,
    UrgentOut,
)
from suites.cache.llc.testbenches.response_unit.env.transactions import DATA_WIDTH, TASK_WIDTHS
from suites.cache.llc.testbenches.response_unit.tests.scenario_support import (
    ScenarioHarness,
    bypass0,
    bypass1,
    drain_active_slots,
    preload_read_slot_old_data,
    rn_dat,
    rn_rsp,
    s4,
    s6,
    sn_dat,
    sn_rsp,
)


class _IndexStringVectorIterator:
    """Iterate a SWIG vector through len/index when its C++ iterator is unsafe."""

    def __init__(self, vector):
        self._vector = vector
        self._index = 0

    def __iter__(self):
        return self

    def __next__(self):
        if self._index >= len(self._vector):
            raise StopIteration
        value = self._vector[self._index]
        self._index += 1
        return value


def _swig_string_vector_iter(vector):
    return _IndexStringVectorIterator(vector)


def _swig_iterator_next(iterator):
    return iterator.next()


_native_swig.SwigPyIterator.__next__ = _swig_iterator_next
_native_swig.StringVector.iterator = _swig_string_vector_iter
_native_swig.StringVector.__iter__ = _swig_string_vector_iter

READ_OPCODES = (0x07, 0x26)


def _seed(request) -> int:
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    print(f"[random] seed={seed}")
    return seed


def _rand_task(
    rng: Random,
    req_id: int,
    *,
    opcode: int,
    txn_id: int | None = None,
    snp_vec: int | None = None,
    repl_snp: int | None = None,
    **overrides: int,
) -> Task:
    """Build a complete legal 31-field task with random payload values."""
    fields = {name: rng.getrandbits(width) for name, width in TASK_WIDTHS.items()}
    fields["reqID"] = req_id & 0xFFF
    fields["txnID"] = (rng.getrandbits(12) if txn_id is None else txn_id) & 0xFFF
    fields["chiOpcode"] = opcode & 0x7F
    if snp_vec is not None:
        fields["snpVec_0"] = snp_vec & 1
    if repl_snp is not None:
        fields["replSnp"] = repl_snp & 1
    fields.update(overrides)
    return Task(**fields)


class _ReqIds:
    """Deterministic unique 12-bit reqID generator (no duplicate in-flight IDs)."""

    def __init__(self, rng: Random) -> None:
        self._next = rng.getrandbits(12)
        self._used: set[int] = set()

    def next(self) -> int:
        while True:
            value = self._next
            self._next = (self._next + 1) & 0xFFF
            if value not in self._used:
                self._used.add(value)
                return value


def _rand_nonread_opcode(rng: Random) -> int:
    pick = rng.randrange(8)
    if pick == 0:
        return 0x1B
    if pick == 1:
        return 0x17
    if pick == 2:
        return 0x42
    opcode = rng.getrandbits(7)
    if opcode in READ_OPCODES:
        opcode = 0x00
    return opcode


def _rand_opcode_not(rng: Random, excluded) -> int:
    opcode = rng.getrandbits(7)
    while opcode in excluded:
        opcode = (opcode + 1) & 0x7F
    return opcode


def _rand_txn_not_in(rng: Random, used: set[int]) -> int:
    for _ in range(0x1000):
        candidate = rng.getrandbits(12)
        if candidate not in used:
            return candidate
    raise AssertionError("no unused 12-bit txnID")


def _priority_beats(old_0, old_1, bp1, bp0, rn, sn):
    """Expected per-beat data under bypass1 > bypass0 > rn > sn > old."""
    data_0, data_1 = old_0, old_1
    if bp1 is not None and ((bp1[0] >> 1) & 1) == 0:
        data_0 = bp1[1]
    elif bp0 is not None:
        data_0 = bp0
    elif rn is not None and ((rn[0] >> 1) & 1) == 0:
        data_0 = rn[1]
    elif sn is not None and ((sn[0] >> 1) & 1) == 0:
        data_0 = sn[1]
    if bp1 is not None and ((bp1[0] >> 1) & 1) == 1:
        data_1 = bp1[1]
    elif rn is not None and ((rn[0] >> 1) & 1) == 1:
        data_1 = rn[1]
    elif sn is not None and ((sn[0] >> 1) & 1) == 1:
        data_1 = sn[1]
    return data_0, data_1


async def _drive(h: ScenarioHarness, response_unit_env, inputs: CycleInputs, matrix_id: str):
    expected, actual = await h.cycle(inputs)
    response_unit_env.compare_snapshot(matrix_id, expected=expected, actual=actual)
    return expected, actual


async def _observe(h: ScenarioHarness, response_unit_env, matrix_id: str):
    expected, actual = await h.cycle()
    response_unit_env.compare_snapshot(matrix_id, expected=expected, actual=actual)
    return expected, actual


async def _release(h: ScenarioHarness, response_unit_env, slot: int, matrix_id: str, timeout: int = 4):
    consecutive = 0
    last = None
    for _ in range(timeout):
        _, last = await _observe(h, response_unit_env, matrix_id)
        if last.respinfo.slot(slot).valid == 0:
            consecutive += 1
            if consecutive >= 2:
                return last
        else:
            consecutive = 0
    raise AssertionError(f"slot {slot} not released within {timeout} cycles")


# ---------------------------------------------------------------------------
# FG-ALLOC
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-SELECT")
async def test_random_alloc_select_occupancy(response_unit_env, request):
    """Random occupancy/channel sequence fills the 16-slot table and overflows."""
    rng = Random(_seed(request))
    h = ScenarioHarness(response_unit_env)
    ids = _ReqIds(rng)
    await h.reset()
    for _ in range(24):
        free = [i for i, slot in enumerate(h.model.slots) if not slot.valid]
        use_s4 = rng.random() < 0.65
        use_s6 = rng.random() < 0.65
        if not use_s4 and not use_s6:
            use_s4 = True
        s4_in = s6_in = None
        if use_s4:
            rid = ids.next()
            opcode = (
                rng.choice(READ_OPCODES)
                if rng.random() < 0.3
                else _rand_nonread_opcode(rng)
            )
            s4_in = s4(
                _rand_task(rng, rid, opcode=opcode, repl_snp=0),
                dat=rng.getrandbits(1),
                snp=rng.getrandbits(1),
                compack=rng.getrandbits(1),
                comp=rng.getrandbits(1),
                is_miss=rng.getrandbits(1),
            )
        if use_s6:
            rid = ids.next()
            opcode = (
                rng.choice(READ_OPCODES)
                if rng.random() < 0.5
                else _rand_nonread_opcode(rng)
            )
            s6_in = s6(
                _rand_task(rng, rid, opcode=opcode, repl_snp=0),
                snp=rng.getrandbits(1),
                data_0=rng.getrandbits(DATA_WIDTH),
                data_1=rng.getrandbits(DATA_WIDTH),
            )
        needed = int(use_s4) + int(use_s6)
        if len(free) < needed:
            matrix = "M-ALLOC-SELECT-FULL"
        elif use_s4 and use_s6:
            matrix = (
                "M-ALLOC-SELECT-DUAL"
                if free[0] == 0
                else "M-ALLOC-SELECT-S6PRIO"
            )
        else:
            matrix = "M-ALLOC-SELECT-SINGLE"
        print(
            f"[random] alloc free={len(free)} s4={use_s4} s6={use_s6} "
            f"matrix={matrix}"
        )
        await _drive(h, response_unit_env, CycleInputs(s4=s4_in, s6=s6_in), matrix)
        await _observe(h, response_unit_env, matrix)
    assert h.model.will_free_mask() == 0
    assert all(slot.valid for slot in h.model.slots)
    await drain_active_slots(h)


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-S4", "S-ALLOC-S6")
async def test_random_alloc_s4_s6_payloads(response_unit_env, request):
    """Random payload/state/data for s4 and s6 allocations with completion."""
    rng = Random(_seed(request))
    h = ScenarioHarness(response_unit_env)
    ids = _ReqIds(rng)
    for _ in range(6):
        await h.reset()
        kind = rng.choice(("s4", "s6"))
        rid = ids.next()
        is_read = rng.random() < 0.5
        opcode = (
            rng.choice(READ_OPCODES) if is_read else _rand_nonread_opcode(rng)
        )
        task = _rand_task(
            rng, rid, opcode=opcode, repl_snp=0, snp_vec=rng.getrandbits(1)
        )
        print(
            f"[random] payload kind={kind} read={is_read} "
            f"opcode={opcode:#x} req={rid:#x}"
        )
        if kind == "s4":
            await _drive(
                h,
                response_unit_env,
                CycleInputs(
                    s4=s4(
                        task,
                        dat=0 if is_read else 1,
                        snp=1,
                        compack=1,
                        comp=1,
                        is_miss=rng.getrandbits(1),
                    )
                ),
                "M-ALLOC-S4-LOAD",
            )
            exp, act = await _observe(h, response_unit_env, "M-ALLOC-S4-FORCED")
            assert act.respinfo.slot(0).valid == 1
            assert act.respinfo.slot(0).reqID == rid
            if is_read:
                assert act.txdat.valid == 0
                await _drive(
                    h,
                    response_unit_env,
                    CycleInputs(
                        bypass0=bypass0(
                            rid, rng.getrandbits(DATA_WIDTH), opcode=0x04
                        )
                    ),
                    "M-ALLOC-S4-FORCED",
                )
                exp, act = await _observe(h, response_unit_env, "M-ALLOC-S4-FORCED")
                assert act.txdat.valid == 1
                await _drive(
                    h,
                    response_unit_env,
                    CycleInputs(ready=ReadyLevels(txdat=1)),
                    "M-ALLOC-S4-FORCED",
                )
            else:
                assert act.txrsp.valid == 1
                await _drive(
                    h,
                    response_unit_env,
                    CycleInputs(ready=ReadyLevels(txrsp=1)),
                    "M-ALLOC-S4-FORCED",
                )
            final = await _release(h, response_unit_env, 0, "M-ALLOC-S4-FORCED")
            assert final.respinfo.valid_mask == 0
        else:
            data_0 = rng.getrandbits(DATA_WIDTH)
            data_1 = rng.getrandbits(DATA_WIDTH)
            await _drive(
                h,
                response_unit_env,
                CycleInputs(
                    s6=s6(task, snp=1, data_0=data_0, data_1=data_1)
                ),
                "M-ALLOC-S6-FORCED",
            )
            exp, act = await _observe(h, response_unit_env, "M-ALLOC-S6-DATA")
            assert act.respinfo.slot(0).valid == 1
            assert act.respinfo.slot(0).reqID == rid
            if is_read:
                assert act.txdat.valid == 1
                assert (act.txdat.data_0, act.txdat.data_1) == (
                    data_0,
                    data_1,
                )
                await _drive(
                    h,
                    response_unit_env,
                    CycleInputs(ready=ReadyLevels(txdat=1)),
                    "M-ALLOC-S6-DATA",
                )
            else:
                assert act.txrsp.valid == 1
                await _drive(
                    h,
                    response_unit_env,
                    CycleInputs(ready=ReadyLevels(txrsp=1)),
                    "M-ALLOC-S6-DATA",
                )
            await _drive(
                h,
                response_unit_env,
                CycleInputs(rnRxrsp=rn_rsp(rid, opcode=0x02)),
                "M-ALLOC-S6-DATA",
            )
            final = await _release(h, response_unit_env, 0, "M-ALLOC-S6-DATA")
            assert final.respinfo.valid_mask == 0


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-FREE", "S-ALLOC-WILLFREE")
async def test_random_alloc_free_willfree(response_unit_env, request):
    """Random completion order, missing-bit hold, will_free no-reuse and clear."""
    rng = Random(_seed(request))
    h = ScenarioHarness(response_unit_env)
    ids = _ReqIds(rng)
    for _ in range(4):
        await h.reset()
        rid = ids.next()
        task = _rand_task(
            rng, rid, opcode=rng.choice(READ_OPCODES), repl_snp=0, snp_vec=1
        )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(s4=s4(task, dat=0, snp=1, compack=0, comp=0)),
            "M-ALLOC-FREE-NEG",
        )
        await _observe(h, response_unit_env, "M-ALLOC-FREE-NEG")
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                bypass0=bypass0(
                    rid, rng.getrandbits(DATA_WIDTH), opcode=0x04
                )
            ),
            "M-ALLOC-FREE-NEG",
        )
        await _observe(h, response_unit_env, "M-ALLOC-FREE-NEG")
        await _drive(
            h,
            response_unit_env,
            CycleInputs(ready=ReadyLevels(txdat=1)),
            "M-ALLOC-FREE-NEG",
        )
        await _observe(h, response_unit_env, "M-ALLOC-FREE-NEG")
        order = rng.choice(("comp_first", "compack_first"))
        comp_op = rng.choice((0x04, 0x05))
        if order == "comp_first":
            first = CycleInputs(snRxrsp=sn_rsp(rid, opcode=comp_op))
            second = CycleInputs(rnRxrsp=rn_rsp(rid, opcode=0x02))
        else:
            first = CycleInputs(rnRxrsp=rn_rsp(rid, opcode=0x02))
            second = CycleInputs(snRxrsp=sn_rsp(rid, opcode=comp_op))
        await _drive(h, response_unit_env, first, "M-ALLOC-FREE-NEG")
        exp, act = await _observe(h, response_unit_env, "M-ALLOC-FREE-NEG")
        assert act.respinfo.slot(0).valid == 1
        new_rid = ids.next()
        new_task = _rand_task(
            rng, new_rid, opcode=_rand_nonread_opcode(rng), repl_snp=0
        )
        await _drive(h, response_unit_env, second, "M-ALLOC-FREE-NEG")
        exp, act = await _drive(
            h,
            response_unit_env,
            CycleInputs(s4=s4(new_task)),
            "M-ALLOC-WILLFREE-NOREUSE",
        )
        assert act.respinfo.slot(0).valid == 0
        assert act.respinfo.slot(1).valid == 0
        exp, act = await _observe(h, response_unit_env, "M-ALLOC-FREE-CLEAR")
        assert act.respinfo.slot(0).valid == 0
        assert act.respinfo.slot(1).valid == 1
        assert act.respinfo.slot(1).reqID == new_rid
        await drain_active_slots(h)


# ---------------------------------------------------------------------------
# FG-COLLECT
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-SNRXDAT-PAIR", "S-SNRXDAT-NOMATCH")
async def test_random_snrxdat_beats_and_nomatch(response_unit_env, request):
    """Random snoop data beats, ignored dataID[0], and random negatives."""
    rng = Random(_seed(request))
    h = ScenarioHarness(response_unit_env)
    ids = _ReqIds(rng)
    for _ in range(3):
        await h.reset()
        rid = ids.next()
        task = _rand_task(
            rng,
            rid,
            opcode=rng.choice(READ_OPCODES),
            repl_snp=0,
            snp_vec=0,
        )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(s4=s4(task, dat=0, snp=1, compack=0, comp=1)),
            "M-SNRXDAT-BEATS",
        )
        await _observe(h, response_unit_env, "M-SNRXDAT-BEATS")
        beat0 = rng.getrandbits(DATA_WIDTH)
        beat1 = rng.getrandbits(DATA_WIDTH)
        data_id_0 = 0
        data_id_1 = 2
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                snRxdat=sn_dat(
                    rid, beat0, data_id=data_id_0, opcode=0x04
                )
            ),
            "M-SNRXDAT-WDATRSP",
        )
        exp, act = await _observe(h, response_unit_env, "M-SNRXDAT-BEATS")
        assert act.respinfo.slot(0).w_compdata == 0
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                snRxdat=sn_dat(
                    rid, beat1, data_id=data_id_1, opcode=0x04
                )
            ),
            "M-SNRXDAT-WDATRSP",
        )
        exp, act = await _observe(h, response_unit_env, "M-SNRXDAT-DATA")
        assert act.respinfo.slot(0).w_compdata == 1
        assert act.txdat.valid == 1
        assert (act.txdat.data_0, act.txdat.data_1) == (beat0, beat1)
        if rng.getrandbits(1):
            bad_txn = (rid + rng.randrange(1, 0x1000)) & 0xFFF
            neg = CycleInputs(
                snRxdat=sn_dat(
                    bad_txn,
                    rng.getrandbits(DATA_WIDTH),
                    data_id=0,
                    opcode=0x04,
                )
            )
        else:
            neg = CycleInputs(
                snRxdat=sn_dat(
                    rid,
                    rng.getrandbits(DATA_WIDTH),
                    data_id=2,
                    opcode=_rand_opcode_not(rng, (0x04,)),
                )
            )
        await _drive(h, response_unit_env, neg, "M-SNRXDAT-NOMATCH")
        exp, act = await _observe(h, response_unit_env, "M-SNRXDAT-NOMATCH")
        assert act.respinfo.slot(0).w_compdata == 1
        assert (act.txdat.data_0, act.txdat.data_1) == (beat0, beat1)
        await _drive(
            h,
            response_unit_env,
            CycleInputs(ready=ReadyLevels(txdat=1)),
            "M-SNRXDAT-DATA",
        )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(rnRxrsp=rn_rsp(rid, opcode=0x02)),
            "M-SNRXDAT-DATA",
        )
        final = await _release(h, response_unit_env, 0, "M-SNRXDAT-DATA")
        assert final.respinfo.valid_mask == 0


@pytest.mark.random
@pytest.mark.scenario("S-RNRXDAT-CLEAN")
async def test_random_rnrxdat_clean(response_unit_env, request):
    """Random RN data beats, dataID[0], srcID and snpVec combinations."""
    rng = Random(_seed(request))
    h = ScenarioHarness(response_unit_env)
    ids = _ReqIds(rng)
    for _ in range(3):
        await h.reset()
        rid = ids.next()
        snp_vec = rng.getrandbits(1)
        task = _rand_task(
            rng,
            rid,
            opcode=rng.choice(READ_OPCODES),
            repl_snp=0,
            snp_vec=snp_vec,
        )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(s4=s4(task, dat=0, snp=0, compack=0, comp=1)),
            "M-RNRXDAT-DATA",
        )
        await _observe(h, response_unit_env, "M-RNRXDAT-DATA")
        src0 = rng.getrandbits(11)
        src1 = rng.getrandbits(11)
        if snp_vec == 1 and src0 != 0 and src1 != 0:
            src0 = 0
        beat0 = rng.getrandbits(DATA_WIDTH)
        beat1 = rng.getrandbits(DATA_WIDTH)
        resp_clean = rng.randrange(4)
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                rnRxdat=rn_dat(
                    rid,
                    beat0,
                    data_id=0,
                    opcode=0x01,
                    resp=resp_clean,
                    src=src0,
                )
            ),
            "M-RNRXDAT-DATA",
        )
        exp, act = await _observe(h, response_unit_env, "M-RNRXDAT-SNP")
        assert act.respinfo.slot(0).w_compdata == 0
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                rnRxdat=rn_dat(
                    rid,
                    beat1,
                    data_id=2,
                    opcode=0x01,
                    resp=resp_clean,
                    src=src1,
                )
            ),
            "M-RNRXDAT-DATA",
        )
        exp, act = await _observe(h, response_unit_env, "M-RNRXDAT-TXDAT")
        assert act.respinfo.slot(0).w_compdata == 1
        assert act.respinfo.slot(0).w_snpRsp == 1
        assert act.txdat.valid == 1
        assert (act.txdat.data_0, act.txdat.data_1) == (beat0, beat1)
        await _drive(
            h,
            response_unit_env,
            CycleInputs(ready=ReadyLevels(txdat=1)),
            "M-RNRXDAT-TXDAT",
        )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(rnRxrsp=rn_rsp(rid, opcode=0x02)),
            "M-RNRXDAT-TXDAT",
        )
        final = await _release(h, response_unit_env, 0, "M-RNRXDAT-TXDAT")
        assert final.respinfo.valid_mask == 0


@pytest.mark.random
@pytest.mark.scenario("S-RNRXDAT-ERR")
async def test_random_rnrxdat_error(response_unit_env, request):
    """Random chiOpcode/resp[2] combinations for the RN error rules."""
    rng = Random(_seed(request))
    h = ScenarioHarness(response_unit_env)
    ids = _ReqIds(rng)
    for _ in range(4):
        await h.reset()
        rid = ids.next()
        chi = rng.choice((0x07, 0x08, 0x09, 0x26))
        task_resp = rng.randrange(4)
        event_resp = 0b100 | rng.randrange(4)
        task = _rand_task(
            rng,
            rid,
            opcode=chi,
            repl_snp=0,
            snp_vec=0,
            resp=task_resp,
        )
        if chi == 0x07:
            matrix = "M-RNRXDAT-ERR-0x7"
        elif chi in (0x08, 0x09):
            matrix = "M-RNRXDAT-ERR-0x8"
        else:
            matrix = "M-RNRXDAT-ERR-0x26"
        await _drive(
            h,
            response_unit_env,
            CycleInputs(s4=s4(task, dat=0, snp=1, compack=0, comp=1)),
            matrix,
        )
        await _observe(h, response_unit_env, matrix)
        beat0 = rng.getrandbits(DATA_WIDTH)
        beat1 = rng.getrandbits(DATA_WIDTH)
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                rnRxdat=rn_dat(
                    rid,
                    beat0,
                    data_id=0,
                    opcode=0x01,
                    resp=event_resp,
                    src=rng.getrandbits(11),
                )
            ),
            matrix,
        )
        await _observe(h, response_unit_env, matrix)
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                rnRxdat=rn_dat(
                    rid,
                    beat1,
                    data_id=2,
                    opcode=0x01,
                    resp=0,
                    src=rng.getrandbits(11),
                )
            ),
            matrix,
        )
        exp, act = await _observe(h, response_unit_env, matrix)
        assert act.respinfo.slot(0).w_compdata == 1
        if chi == 0x07:
            assert act.txdat.valid == 1
            assert act.txdat.resp == (task_resp | 0x04)
            await _drive(
                h,
                response_unit_env,
                CycleInputs(ready=ReadyLevels(txdat=1)),
                matrix,
            )
        elif chi in (0x08, 0x09):
            assert act.txrsp.valid == 0
            await _drive(
                h,
                response_unit_env,
                CycleInputs(
                    snRxrsp=sn_rsp(
                        rid, opcode=rng.choice((0x04, 0x05))
                    )
                ),
                matrix,
            )
            exp, act = await _observe(h, response_unit_env, matrix)
            assert act.txrsp.valid == 1
            assert act.txrsp.resp == task_resp
            await _drive(
                h,
                response_unit_env,
                CycleInputs(ready=ReadyLevels(txrsp=1)),
                matrix,
            )
        else:
            assert act.txdat.valid == 1
            assert act.txdat.resp == task_resp
            await _drive(
                h,
                response_unit_env,
                CycleInputs(ready=ReadyLevels(txdat=1)),
                matrix,
            )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(rnRxrsp=rn_rsp(rid, opcode=0x02)),
            matrix,
        )
        final = await _release(h, response_unit_env, 0, matrix)
        assert final.respinfo.valid_mask == 0


@pytest.mark.random
@pytest.mark.scenario("S-BYPASS-0", "S-BYPASS-1", "S-BYPASS-PRIO")
async def test_random_bypass_family(response_unit_env, request):
    """Random bypass data/dataID and simultaneous-source priority mixes."""
    rng = Random(_seed(request))
    h = ScenarioHarness(response_unit_env)
    ids = _ReqIds(rng)

    async def prepare_slot():
        await drain_active_slots(h)
        rid = ids.next()
        old_0 = rng.getrandbits(DATA_WIDTH)
        old_1 = rng.getrandbits(DATA_WIDTH)
        await preload_read_slot_old_data(h, rid, old_0, old_1)
        task = _rand_task(rng, rid, opcode=0x07, repl_snp=0, snp_vec=0)
        await _drive(
            h,
            response_unit_env,
            CycleInputs(s4=s4(task, dat=0, snp=1, compack=0, comp=1)),
            "M-BYPASS-OLD",
        )
        exp, act = await _observe(h, response_unit_env, "M-BYPASS-OLD")
        assert act.respinfo.slot(0).valid == 1
        assert act.respinfo.slot(0).w_compdata == 0
        return rid, old_0, old_1

    rid, old_0, old_1 = await prepare_slot()
    new_0 = rng.getrandbits(DATA_WIDTH)
    await _drive(
        h,
        response_unit_env,
        CycleInputs(bypass0=bypass0(rid, new_0, opcode=0x04)),
        "M-BYPASS-0-DATA",
    )
    exp, act = await _observe(h, response_unit_env, "M-BYPASS-0-OTHER")
    assert act.txdat.valid == 1
    assert (act.txdat.data_0, act.txdat.data_1) == (new_0, old_1)

    rid, old_0, old_1 = await prepare_slot()
    data_id = rng.getrandbits(1) << 1
    new_1 = rng.getrandbits(DATA_WIDTH)
    await _drive(
        h,
        response_unit_env,
        CycleInputs(
            bypass1=bypass1(rid, new_1, data_id=data_id, opcode=0x04)
        ),
        "M-BYPASS-1-DATA",
    )
    exp, act = await _observe(h, response_unit_env, "M-BYPASS-1-DATA")
    assert act.txdat.valid == 1
    if (data_id >> 1) & 1:
        assert (act.txdat.data_0, act.txdat.data_1) == (old_0, new_1)
    else:
        assert (act.txdat.data_0, act.txdat.data_1) == (new_1, old_1)

    for _ in range(4):
        rid, old_0, old_1 = await prepare_slot()
        include_bp1 = rng.getrandbits(1)
        include_bp0 = rng.getrandbits(1) or not include_bp1
        include_rn = rng.getrandbits(1)
        include_sn = rng.getrandbits(1)
        bp1_arg = bp0_arg = rn_arg = sn_arg = None
        kwargs = {}
        if include_bp1:
            bp1_arg = (
                rng.getrandbits(1) << 1,
                rng.getrandbits(DATA_WIDTH),
            )
            kwargs["bypass1"] = bypass1(
                rid, bp1_arg[1], data_id=bp1_arg[0], opcode=0x04
            )
        if include_bp0:
            bp0_arg = rng.getrandbits(DATA_WIDTH)
            kwargs["bypass0"] = bypass0(rid, bp0_arg, opcode=0x04)
        if include_rn:
            rn_arg = (
                rng.getrandbits(1) << 1,
                rng.getrandbits(DATA_WIDTH),
            )
            kwargs["rnRxdat"] = rn_dat(
                rid,
                rn_arg[1],
                data_id=rn_arg[0],
                opcode=0x01,
                resp=rng.randrange(4),
                src=rng.getrandbits(11),
            )
        if include_sn:
            sn_arg = (
                rng.getrandbits(1) << 1,
                rng.getrandbits(DATA_WIDTH),
            )
            kwargs["snRxdat"] = sn_dat(
                rid, sn_arg[1], data_id=sn_arg[0], opcode=0x04
            )
        await _drive(h, response_unit_env, CycleInputs(**kwargs), "M-BYPASS-PRIO")
        exp, act = await _observe(h, response_unit_env, "M-BYPASS-OLD")
        expected_0, expected_1 = _priority_beats(
            old_0, old_1, bp1_arg, bp0_arg, rn_arg, sn_arg
        )
        assert act.txdat.valid == 1
        assert (act.txdat.data_0, act.txdat.data_1) == (
            expected_0,
            expected_1,
        )
    await drain_active_slots(h)


# ---------------------------------------------------------------------------
# Snoop/RN response families
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario(
    "S-SNRXSP", "S-SNRXSP-CONFLICT", "S-SNRXSP-NOMATCH"
)
async def test_random_snrxsp_family(response_unit_env, request):
    """Random snoop responses, RN error conflict and random nomatch inputs."""
    rng = Random(_seed(request))
    h = ScenarioHarness(response_unit_env)
    ids = _ReqIds(rng)

    for _ in range(3):
        await h.reset()
        rid = ids.next()
        task = _rand_task(
            rng, rid, opcode=_rand_nonread_opcode(rng), repl_snp=0
        )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=0)),
            "M-SNRXSP-SET",
        )
        await _observe(h, response_unit_env, "M-SNRXSP-SET")
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                snRxrsp=sn_rsp(
                    rid, opcode=rng.choice((0x04, 0x05))
                )
            ),
            "M-SNRXSP-SET",
        )
        exp, act = await _observe(h, response_unit_env, "M-SNRXSP-ELIG")
        assert act.txrsp.valid == 1
        await _drive(
            h,
            response_unit_env,
            CycleInputs(ready=ReadyLevels(txrsp=1)),
            "M-SNRXSP-ELIG",
        )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(rnRxrsp=rn_rsp(rid, opcode=0x02)),
            "M-SNRXSP-ELIG",
        )
        final = await _release(h, response_unit_env, 0, "M-SNRXSP-ELIG")
        assert final.respinfo.valid_mask == 0

    for _ in range(3):
        await h.reset()
        rid = ids.next()
        chi = rng.choice((0x08, 0x09))
        task = _rand_task(
            rng,
            rid,
            opcode=chi,
            repl_snp=0,
            snp_vec=0,
            resp=rng.randrange(4),
        )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=1)),
            "M-SNRXSP-SUPPRESS",
        )
        exp, act = await _observe(h, response_unit_env, "M-SNRXSP-SUPPRESS")
        assert act.txrsp.valid == 1
        first_beat = rng.getrandbits(1)
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                snRxrsp=sn_rsp(
                    rid, opcode=rng.choice((0x04, 0x05))
                ),
                rnRxdat=rn_dat(
                    rid,
                    rng.getrandbits(DATA_WIDTH),
                    data_id=first_beat,
                    opcode=0x01,
                    resp=0b100,
                    src=rng.getrandbits(11),
                ),
            ),
            "M-SNRXSP-SUPPRESS",
        )
        exp, act = await _observe(h, response_unit_env, "M-SNRXSP-SUPPRESS")
        assert act.txrsp.valid == 0
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                snRxrsp=sn_rsp(
                    rid, opcode=rng.choice((0x04, 0x05))
                ),
                rnRxdat=rn_dat(
                    rid,
                    rng.getrandbits(DATA_WIDTH),
                    data_id=2 | (1 - first_beat),
                    opcode=0x01,
                    resp=0,
                    src=rng.getrandbits(11),
                ),
            ),
            "M-SNRXSP-SUPPRESS",
        )
        exp, act = await _observe(h, response_unit_env, "M-SNRXSP-SUPPRESS")
        assert act.txrsp.valid == 1
        await _drive(
            h,
            response_unit_env,
            CycleInputs(ready=ReadyLevels(txrsp=1)),
            "M-SNRXSP-SUPPRESS",
        )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(rnRxrsp=rn_rsp(rid, opcode=0x02)),
            "M-SNRXSP-SUPPRESS",
        )
        final = await _release(h, response_unit_env, 0, "M-SNRXSP-SUPPRESS")
        assert final.respinfo.valid_mask == 0

    await h.reset()
    rid = ids.next()
    task = _rand_task(
        rng, rid, opcode=_rand_nonread_opcode(rng), repl_snp=0, snp_vec=0
    )
    await _drive(
        h,
        response_unit_env,
        CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=0)),
        "M-SNRXSP-NOMATCH",
    )
    exp, act = await _observe(h, response_unit_env, "M-SNRXSP-NOMATCH")
    assert act.txrsp.valid == 0
    for _ in range(4):
        if rng.getrandbits(1):
            bad_txn = (rid + rng.randrange(1, 0x1000)) & 0xFFF
            bad_op = rng.choice((0x04, 0x05))
        else:
            bad_txn = rid
            bad_op = _rand_opcode_not(rng, (0x04, 0x05))
        await _drive(
            h,
            response_unit_env,
            CycleInputs(snRxrsp=sn_rsp(bad_txn, opcode=bad_op)),
            "M-SNRXSP-NOMATCH",
        )
        exp, act = await _observe(h, response_unit_env, "M-SNRXSP-NOMATCH")
        assert act.txrsp.valid == 0
    await _drive(
        h,
        response_unit_env,
        CycleInputs(
            snRxrsp=sn_rsp(rid, opcode=rng.choice((0x04, 0x05)))
        ),
        "M-SNRXSP-NOMATCH",
    )
    exp, act = await _observe(h, response_unit_env, "M-SNRXSP-NOMATCH")
    assert act.txrsp.valid == 1
    await _drive(
        h,
        response_unit_env,
        CycleInputs(ready=ReadyLevels(txrsp=1)),
        "M-SNRXSP-NOMATCH",
    )
    await _drive(
        h,
        response_unit_env,
        CycleInputs(rnRxrsp=rn_rsp(rid, opcode=0x02)),
        "M-SNRXSP-NOMATCH",
    )
    final = await _release(h, response_unit_env, 0, "M-SNRXSP-NOMATCH")
    assert final.respinfo.valid_mask == 0


@pytest.mark.random
@pytest.mark.scenario("S-RNRXSP-SNP", "S-RNRXSP-COMPACK")
async def test_random_rnrxsp_family(response_unit_env, request):
    """Random snoop-vector recalculation and completion-acknowledge flows."""
    rng = Random(_seed(request))
    h = ScenarioHarness(response_unit_env)
    ids = _ReqIds(rng)

    for _ in range(4):
        await h.reset()
        rid = ids.next()
        snp_vec = rng.getrandbits(1)
        dat = rng.getrandbits(1)
        task = _rand_task(
            rng,
            rid,
            opcode=_rand_nonread_opcode(rng),
            repl_snp=0,
            snp_vec=snp_vec,
        )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(s4=s4(task, dat=dat, snp=0, compack=0, comp=0)),
            "M-RNRXSP-SNP-UPDATE",
        )
        await _observe(h, response_unit_env, "M-RNRXSP-SNP-UPDATE")
        src = rng.getrandbits(11)
        await _drive(
            h,
            response_unit_env,
            CycleInputs(rnRxrsp=rn_rsp(rid, opcode=0x01, src=src)),
            "M-RNRXSP-SNP-UPDATE",
        )
        exp, act = await _observe(h, response_unit_env, "M-RNRXSP-URGENT-RECALC")
        assert act.respinfo.slot(0).w_snpRsp == 1 - (
            snp_vec & int(src != 0)
        )
        await drain_active_slots(h)

    for _ in range(3):
        await h.reset()
        rid = ids.next()
        task = _rand_task(
            rng,
            rid,
            opcode=rng.choice(READ_OPCODES),
            repl_snp=0,
            snp_vec=1,
        )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(s4=s4(task, dat=1, snp=1, compack=0, comp=0)),
            "M-COMPACK-SET",
        )
        await _observe(h, response_unit_env, "M-COMPACK-SET")
        await _drive(
            h,
            response_unit_env,
            CycleInputs(ready=ReadyLevels(txdat=1)),
            "M-COMPACK-SET",
        )
        await _observe(h, response_unit_env, "M-COMPACK-SET")
        await _drive(
            h,
            response_unit_env,
            CycleInputs(rnRxrsp=rn_rsp(rid, opcode=0x02)),
            "M-COMPACK-SET",
        )
        exp, act = await _observe(h, response_unit_env, "M-COMPACK-SET")
        assert act.respinfo.slot(0).w_compack == 1
        assert act.respinfo.slot(0).valid == 1
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                snRxrsp=sn_rsp(
                    rid, opcode=rng.choice((0x04, 0x05))
                )
            ),
            "M-COMPACK-RELEASE",
        )
        exp, act = await _observe(h, response_unit_env, "M-COMPACK-RELEASE")
        assert act.respinfo.slot(0).valid == 0
        exp, act = await _observe(h, response_unit_env, "M-COMPACK-RELEASE")
        assert act.respinfo.slot(0).valid == 0


@pytest.mark.random
@pytest.mark.scenario("S-RN-COMBINED")
async def test_random_rn_combined(response_unit_env, request):
    """Random combined rnRxdat+rnRxrsp srcID/snpVec/beat combinations."""
    rng = Random(_seed(request))
    h = ScenarioHarness(response_unit_env)
    ids = _ReqIds(rng)
    for _ in range(3):
        await h.reset()
        rid = ids.next()
        snp_vec = rng.getrandbits(1)
        task = _rand_task(
            rng,
            rid,
            opcode=rng.choice(READ_OPCODES),
            repl_snp=0,
            snp_vec=snp_vec,
            resp=rng.randrange(4),
        )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(s4=s4(task, dat=0, snp=0, compack=0, comp=1)),
            "M-RN-COMBINED-SNP",
        )
        await _observe(h, response_unit_env, "M-RN-COMBINED-SNP")
        src_rn = rng.getrandbits(11)
        src_rsp = rng.getrandbits(11)
        if snp_vec == 1 and src_rn != 0 and src_rsp != 0:
            src_rn = 0
        beat0 = rng.getrandbits(DATA_WIDTH)
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                rnRxdat=rn_dat(
                    rid,
                    beat0,
                    data_id=0,
                    opcode=0x01,
                    resp=0,
                    src=src_rn,
                ),
                rnRxrsp=rn_rsp(rid, opcode=0x01, src=src_rsp),
            ),
            "M-RN-COMBINED-SNP",
        )
        exp, act = await _observe(h, response_unit_env, "M-RN-COMBINED-URGENT")
        response_unit_env.compare_snapshot(
            "M-RN-COMBINED-DATA", expected=exp, actual=act
        )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(ready=ReadyLevels(urgentRead=1)),
            "M-RN-COMBINED-URGENT",
        )
        await _observe(h, response_unit_env, "M-RN-COMBINED-URGENT")
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                rnRxdat=rn_dat(
                    rid,
                    rng.getrandbits(DATA_WIDTH),
                    data_id=2,
                    opcode=0x01,
                    resp=0,
                    src=rng.getrandbits(11),
                )
            ),
            "M-RN-COMBINED-DATA",
        )
        exp, act = await _observe(h, response_unit_env, "M-RN-COMBINED-DATA")
        assert act.respinfo.slot(0).w_snpRsp == 1
        assert act.respinfo.slot(0).w_compdata == 1
        assert act.txdat.valid == 1
        await _drive(
            h,
            response_unit_env,
            CycleInputs(ready=ReadyLevels(txdat=1)),
            "M-RN-COMBINED-DATA",
        )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(rnRxrsp=rn_rsp(rid, opcode=0x02)),
            "M-RN-COMBINED-DATA",
        )
        final = await _release(h, response_unit_env, 0, "M-RN-COMBINED-DATA")
        assert final.respinfo.valid_mask == 0


@pytest.mark.random
@pytest.mark.scenario("S-MATCH-UNIQUE")
async def test_random_match_unique(response_unit_env, request):
    """Random channel/slot match and nomatch events with unique reqIDs."""
    rng = Random(_seed(request))
    h = ScenarioHarness(response_unit_env)
    ids = _ReqIds(rng)
    await h.reset()
    tasks = []
    for _ in range(3):
        rid = ids.next()
        task = _rand_task(
            rng,
            rid,
            opcode=_rand_nonread_opcode(rng),
            repl_snp=0,
            snp_vec=rng.getrandbits(1),
        )
        tasks.append(task)
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                s4=s4(
                    task,
                    dat=rng.getrandbits(1),
                    snp=0,
                    compack=0,
                    comp=0,
                )
            ),
            "M-MATCH-KEY",
        )
    await _observe(h, response_unit_env, "M-MATCH-KEY")
    valid_ids = {task.reqID for task in tasks}
    for _ in range(10):
        target_idx = rng.randrange(3)
        target = h.model.slots[target_idx].task
        channel = rng.choice(
            (
                "snRxdat",
                "snRxrsp",
                "bypass0",
                "bypass1",
                "rnRxdat",
                "rnRxrsp_snp",
            )
        )
        do_match = rng.random() < 0.7
        if channel == "snRxdat":
            opcode = 0x04
            txn = (
                target.reqID
                if do_match
                else _rand_txn_not_in(rng, valid_ids)
            )
            if not do_match and rng.getrandbits(1):
                txn = target.reqID
                opcode = _rand_opcode_not(rng, (0x04,))
            inputs = CycleInputs(
                snRxdat=sn_dat(
                    txn,
                    rng.getrandbits(DATA_WIDTH),
                    data_id=rng.getrandbits(1) << 1,
                    opcode=opcode,
                )
            )
            will_match = opcode == 0x04 and txn == target.reqID
        elif channel == "snRxrsp":
            opcode = rng.choice((0x04, 0x05))
            txn = (
                target.reqID
                if do_match
                else _rand_txn_not_in(rng, valid_ids)
            )
            if not do_match and rng.getrandbits(1):
                txn = target.reqID
                opcode = _rand_opcode_not(rng, (0x04, 0x05))
            inputs = CycleInputs(snRxrsp=sn_rsp(txn, opcode=opcode))
            will_match = (
                opcode in (0x04, 0x05) and txn == target.reqID
            )
        elif channel == "bypass0":
            opcode = 0x04
            txn = (
                target.reqID
                if do_match
                else _rand_txn_not_in(rng, valid_ids)
            )
            if not do_match and rng.getrandbits(1):
                txn = target.reqID
                opcode = _rand_opcode_not(rng, (0x04,))
            inputs = CycleInputs(
                bypass0=bypass0(
                    txn, rng.getrandbits(DATA_WIDTH), opcode=opcode
                )
            )
            will_match = opcode == 0x04 and txn == target.reqID
        elif channel == "bypass1":
            opcode = 0x04
            txn = (
                target.reqID
                if do_match
                else _rand_txn_not_in(rng, valid_ids)
            )
            if not do_match and rng.getrandbits(1):
                txn = target.reqID
                opcode = _rand_opcode_not(rng, (0x04,))
            inputs = CycleInputs(
                bypass1=bypass1(
                    txn,
                    rng.getrandbits(DATA_WIDTH),
                    data_id=rng.getrandbits(1) << 1,
                    opcode=opcode,
                )
            )
            will_match = opcode == 0x04 and txn == target.reqID
        elif channel == "rnRxdat":
            opcode = 0x01
            txn = (
                target.reqID
                if do_match
                else _rand_txn_not_in(rng, valid_ids)
            )
            if not do_match and rng.getrandbits(1):
                txn = target.reqID
                opcode = _rand_opcode_not(rng, (0x01,))
            inputs = CycleInputs(
                rnRxdat=rn_dat(
                    txn,
                    rng.getrandbits(DATA_WIDTH),
                    data_id=rng.getrandbits(1) << 1,
                    opcode=opcode,
                    resp=rng.randrange(4),
                    src=rng.getrandbits(11),
                )
            )
            will_match = opcode == 0x01 and txn == target.reqID
        else:
            opcode = 0x01
            txn = (
                target.reqID
                if do_match
                else _rand_txn_not_in(rng, valid_ids)
            )
            if not do_match and rng.getrandbits(1):
                txn = target.reqID
                opcode = _rand_opcode_not(rng, (0x01, 0x02))
            inputs = CycleInputs(
                rnRxrsp=rn_rsp(
                    txn, opcode=opcode, src=rng.getrandbits(11)
                )
            )
            will_match = (
                opcode == 0x01
                and txn == target.reqID
                and h.model.slots[target_idx].state_w_snpRsp == 0
            )
        matrix = "M-MATCH-KEY" if will_match else "M-MATCH-NOMATCH"
        _, pre_act = await _drive(h, response_unit_env, inputs, matrix)
        exp, act = await _observe(h, response_unit_env, matrix)
        if will_match:
            for index in range(3):
                if index != target_idx:
                    assert (
                        act.respinfo.slot(index)
                        == pre_act.respinfo.slot(index)
                    )
        else:
            assert act.respinfo.slots == pre_act.respinfo.slots
    await drain_active_slots(h)


# ---------------------------------------------------------------------------
# FG-OUTPUT / FG-URGENT
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-TX-RSP", "S-TX-DAT")
async def test_random_tx_outputs(response_unit_env, request):
    """Random txrsp opcode/miss/payload and txdat read/data payloads."""
    rng = Random(_seed(request))
    h = ScenarioHarness(response_unit_env)
    ids = _ReqIds(rng)

    for _ in range(5):
        await h.reset()
        rid = ids.next()
        opcode = _rand_nonread_opcode(rng)
        task = _rand_task(rng, rid, opcode=opcode, repl_snp=0)
        is_miss = rng.getrandbits(1)
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                s4=s4(
                    task,
                    dat=1,
                    snp=1,
                    compack=0,
                    comp=1,
                    is_miss=is_miss,
                )
            ),
            "M-TXRSP-QUALIFY",
        )
        exp, act = await _observe(h, response_unit_env, "M-TXRSP-MAP")
        response_unit_env.compare_snapshot(
            "M-TXRSP-FIELDS", expected=exp, actual=act
        )
        response_unit_env.compare_snapshot(
            "M-TXRSP-NOCOMPACK", expected=exp, actual=act
        )
        assert act.txrsp.valid == 1
        assert act.respinfo.slot(0).w_compack == 0
        await _drive(
            h,
            response_unit_env,
            CycleInputs(ready=ReadyLevels(txrsp=1)),
            "M-TXRSP-HANDSHAKE",
        )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(rnRxrsp=rn_rsp(rid, opcode=0x02)),
            "M-TXRSP-HANDSHAKE",
        )
        final = await _release(h, response_unit_env, 0, "M-TXRSP-HANDSHAKE")
        assert final.respinfo.valid_mask == 0

    for _ in range(5):
        await h.reset()
        rid = ids.next()
        task = _rand_task(
            rng,
            rid,
            opcode=rng.choice(READ_OPCODES),
            repl_snp=0,
        )
        data_0 = rng.getrandbits(DATA_WIDTH)
        data_1 = rng.getrandbits(DATA_WIDTH)
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                s6=s6(task, snp=1, data_0=data_0, data_1=data_1)
            ),
            "M-TXDAT-QUALIFY",
        )
        exp, act = await _observe(h, response_unit_env, "M-TXDAT-FIELDS")
        assert act.txdat.valid == 1
        assert (act.txdat.data_0, act.txdat.data_1) == (data_0, data_1)
        await _drive(
            h,
            response_unit_env,
            CycleInputs(ready=ReadyLevels(txdat=1)),
            "M-TXDAT-HANDSHAKE",
        )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(rnRxrsp=rn_rsp(rid, opcode=0x02)),
            "M-TXDAT-HANDSHAKE",
        )
        final = await _release(h, response_unit_env, 0, "M-TXDAT-HANDSHAKE")
        assert final.respinfo.valid_mask == 0


@pytest.mark.random
@pytest.mark.scenario("S-TX-ARB")
async def test_random_tx_arb(response_unit_env, request):
    """Random eligible slot sets and ready patterns for both round-robin arbiters."""
    rng = Random(_seed(request))
    h = ScenarioHarness(response_unit_env)
    ids = _ReqIds(rng)
    await h.reset()
    n_rsp = rng.randint(2, 4)
    n_dat = rng.randint(2, 4)
    for _ in range(n_rsp):
        rid = ids.next()
        task = _rand_task(
            rng, rid, opcode=_rand_nonread_opcode(rng), repl_snp=0
        )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                s4=s4(task, dat=1, snp=1, compack=0, comp=1)
            ),
            "M-TXARB-RR",
        )
    for _ in range(n_dat):
        rid = ids.next()
        task = _rand_task(
            rng, rid, opcode=rng.choice(READ_OPCODES), repl_snp=0
        )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                s6=s6(
                    task,
                    snp=1,
                    data_0=rng.getrandbits(DATA_WIDTH),
                    data_1=rng.getrandbits(DATA_WIDTH),
                )
            ),
            "M-TXARB-RR",
        )
    exp, act = await _observe(h, response_unit_env, "M-TXARB-RR")
    assert act.txrsp.valid == 1 and act.txdat.valid == 1
    for _ in range(30):
        ready = ReadyLevels(
            txrsp=rng.getrandbits(1),
            txdat=rng.getrandbits(1),
            urgentRead=0,
        )
        await _drive(
            h, response_unit_env, CycleInputs(ready=ready), "M-TXARB-RR"
        )
        exp, act = await _observe(h, response_unit_env, "M-TXARB-TWOCH")
        if act.txrsp.valid and act.txdat.valid:
            response_unit_env.compare_snapshot(
                "M-TXARB-TWOCH", expected=exp, actual=act
            )
    for _ in range(16):
        await _drive(
            h,
            response_unit_env,
            CycleInputs(ready=ReadyLevels(txrsp=1, txdat=1)),
            "M-TXARB-NOSTARVE",
        )
        exp, act = await _observe(h, response_unit_env, "M-TXARB-NOSTARVE")
        if act.txrsp.valid == 0 and act.txdat.valid == 0:
            break
    else:
        raise AssertionError(
            "eligible tx slots were not all served within 16 cycles"
        )
    assert act.txrsp.valid == 0 and act.txdat.valid == 0
    await drain_active_slots(h)


@pytest.mark.random
@pytest.mark.scenario("S-TXBP-OBSERVE")
async def test_random_tx_backpressure(response_unit_env, request):
    """Random backpressure windows with new eligible slots arriving."""
    rng = Random(_seed(request))
    h = ScenarioHarness(response_unit_env)
    ids = _ReqIds(rng)
    await h.reset()
    rid0 = ids.next()
    t0 = _rand_task(
        rng, rid0, opcode=_rand_nonread_opcode(rng), repl_snp=0
    )
    await _drive(
        h,
        response_unit_env,
        CycleInputs(s4=s4(t0, dat=1, snp=1, compack=0, comp=1)),
        "M-TXBP-VALID",
    )
    rid1 = ids.next()
    t1 = _rand_task(
        rng, rid1, opcode=rng.choice(READ_OPCODES), repl_snp=0
    )
    await _drive(
        h,
        response_unit_env,
        CycleInputs(
            s6=s6(
                t1,
                snp=1,
                data_0=rng.getrandbits(DATA_WIDTH),
                data_1=rng.getrandbits(DATA_WIDTH),
            )
        ),
        "M-TXBP-VALID",
    )
    for _ in range(rng.randint(3, 8)):
        if rng.random() < 0.5:
            rid = ids.next()
            if rng.getrandbits(1):
                t = _rand_task(
                    rng, rid, opcode=_rand_nonread_opcode(rng), repl_snp=0
                )
                inputs = CycleInputs(
                    s4=s4(t, dat=1, snp=1, compack=0, comp=1)
                )
            else:
                t = _rand_task(
                    rng, rid, opcode=rng.choice(READ_OPCODES), repl_snp=0
                )
                inputs = CycleInputs(
                    s6=s6(
                        t,
                        snp=1,
                        data_0=rng.getrandbits(DATA_WIDTH),
                        data_1=rng.getrandbits(DATA_WIDTH),
                    )
                )
        else:
            inputs = CycleInputs()
        exp, act = await _drive(h, response_unit_env, inputs, "M-TXBP-COMB")
        assert act.txrsp.valid == 1 or act.txdat.valid == 1
    for _ in range(24):
        ready = ReadyLevels(
            txrsp=rng.getrandbits(1),
            txdat=rng.getrandbits(1),
            urgentRead=0,
        )
        await _drive(
            h, response_unit_env, CycleInputs(ready=ready), "M-TXBP-VALID"
        )
        exp, act = await _observe(h, response_unit_env, "M-TXBP-COMB")
        if (
            h.model.outputs().txrsp.valid == 0
            and h.model.outputs().txdat.valid == 0
        ):
            break
    for _ in range(16):
        if (
            h.model.outputs().txrsp.valid == 0
            and h.model.outputs().txdat.valid == 0
        ):
            break
        await _drive(
            h,
            response_unit_env,
            CycleInputs(ready=ReadyLevels(txrsp=1, txdat=1)),
            "M-TXBP-VALID",
        )
        await _observe(h, response_unit_env, "M-TXBP-COMB")
    assert (
        h.model.outputs().txrsp.valid == 0
        and h.model.outputs().txdat.valid == 0
    )
    await drain_active_slots(h)


@pytest.mark.random
@pytest.mark.scenario("S-URGENT")
async def test_random_urgent(response_unit_env, request):
    """Random urgent-eligible slot sets, recalculation and ready patterns."""
    rng = Random(_seed(request))
    h = ScenarioHarness(response_unit_env)
    ids = _ReqIds(rng)
    await h.reset()
    n = rng.randint(2, 5)
    tasks = []
    for _ in range(n):
        rid = ids.next()
        task = _rand_task(
            rng,
            rid,
            opcode=_rand_nonread_opcode(rng),
            repl_snp=0,
            snp_vec=rng.getrandbits(1),
        )
        tasks.append(task)
        await _drive(
            h,
            response_unit_env,
            CycleInputs(s4=s4(task, dat=0, snp=0, compack=0, comp=0)),
            "M-URGENT-ALLOC",
        )
        exp, act = await _observe(h, response_unit_env, "M-URGENT-ALLOC")
        assert act.urgentRead.valid == 0
    order = list(range(n))
    rng.shuffle(order)
    for index in order:
        task = tasks[index]
        if task.snpVec_0 == 0:
            src = rng.getrandbits(11)
        else:
            src = 0 if rng.getrandbits(1) else rng.randrange(1, 1 << 11)
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                rnRxrsp=rn_rsp(task.reqID, opcode=0x01, src=src)
            ),
            "M-URGENT-RECALC",
        )
        exp, act = await _observe(h, response_unit_env, "M-URGENT-PRIO")
        if act.urgentRead.valid:
            response_unit_env.compare_snapshot(
                "M-URGENT-PRIO", expected=exp, actual=act
            )
    for _ in range(12):
        ready = ReadyLevels(urgentRead=rng.getrandbits(1))
        await _drive(
            h, response_unit_env, CycleInputs(ready=ready), "M-URGENT-HANDSHAKE"
        )
        exp, act = await _observe(h, response_unit_env, "M-URGENT-HANDSHAKE")
        if act.urgentRead.valid == 0:
            break
    for _ in range(n + 2):
        exp, act = await _observe(h, response_unit_env, "M-URGENT-HANDSHAKE")
        if act.urgentRead.valid == 0:
            break
        await _drive(
            h,
            response_unit_env,
            CycleInputs(ready=ReadyLevels(urgentRead=1)),
            "M-URGENT-HANDSHAKE",
        )
    rid = ids.next()
    task = _rand_task(
        rng, rid, opcode=_rand_nonread_opcode(rng), repl_snp=0
    )
    await _drive(
        h,
        response_unit_env,
        CycleInputs(s4=s4(task, dat=0, snp=0, compack=0, comp=0)),
        "M-URGENT-ALLOC",
    )
    exp, act = await _observe(h, response_unit_env, "M-URGENT-ALLOC")
    assert act.urgentRead.valid == 0
    await drain_active_slots(h)


# ---------------------------------------------------------------------------
# FG-INFO / FG-RESET
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-INFO-VIEW", "S-INFO-COMPACK-OBS")
async def test_random_respinfo(response_unit_env, request):
    """Random multi-slot state, updates and same/next-cycle compack views."""
    rng = Random(_seed(request))
    h = ScenarioHarness(response_unit_env)
    ids = _ReqIds(rng)
    await h.reset()
    tasks = []
    for _ in range(rng.randint(2, 4)):
        rid = ids.next()
        kind = rng.choice(("s4", "s6"))
        task = _rand_task(
            rng,
            rid,
            opcode=rng.choice((0x00, 0x07, 0x26, 0x1B, 0x42)),
            repl_snp=0,
            snp_vec=rng.getrandbits(1),
        )
        tasks.append(task)
        if kind == "s4":
            inputs = CycleInputs(
                s4=s4(
                    task,
                    dat=rng.getrandbits(1),
                    snp=rng.getrandbits(1),
                    compack=rng.getrandbits(1),
                    comp=rng.getrandbits(1),
                    is_miss=rng.getrandbits(1),
                )
            )
        else:
            inputs = CycleInputs(
                s6=s6(
                    task,
                    snp=rng.getrandbits(1),
                    data_0=rng.getrandbits(DATA_WIDTH),
                    data_1=rng.getrandbits(DATA_WIDTH),
                )
            )
        await _drive(h, response_unit_env, inputs, "M-INFO-FIELDS")
        await _observe(h, response_unit_env, "M-INFO-FIELDS")
    for _ in range(12):
        alive = [
            task
            for task in tasks
            if any(
                slot.valid and slot.task.reqID == task.reqID
                for slot in h.model.slots
            )
        ]
        if not alive:
            break
        task = rng.choice(alive)
        action = rng.choice(
            ("compack", "bypass", "rn_snp", "sn_rsp", "idle")
        )
        if action == "compack":
            await _drive(
                h,
                response_unit_env,
                CycleInputs(
                    rnRxrsp=rn_rsp(task.reqID, opcode=0x02)
                ),
                "M-INFO-COMPACK-COMB",
            )
            await _observe(h, response_unit_env, "M-INFO-COMPACK-REG")
        elif action == "bypass":
            data = rng.getrandbits(DATA_WIDTH)
            if rng.getrandbits(1):
                inputs = CycleInputs(
                    bypass0=bypass0(task.reqID, data, opcode=0x04)
                )
            else:
                inputs = CycleInputs(
                    bypass1=bypass1(
                        task.reqID,
                        data,
                        data_id=rng.getrandbits(1) << 1,
                        opcode=0x04,
                    )
                )
            await _drive(h, response_unit_env, inputs, "M-INFO-FIELDS")
            await _observe(h, response_unit_env, "M-INFO-FIELDS")
        elif action == "rn_snp":
            await _drive(
                h,
                response_unit_env,
                CycleInputs(
                    rnRxrsp=rn_rsp(
                        task.reqID,
                        opcode=0x01,
                        src=rng.getrandbits(11),
                    )
                ),
                "M-INFO-FIELDS",
            )
            await _observe(h, response_unit_env, "M-INFO-FIELDS")
        elif action == "sn_rsp":
            await _drive(
                h,
                response_unit_env,
                CycleInputs(
                    snRxrsp=sn_rsp(
                        task.reqID,
                        opcode=rng.choice((0x04, 0x05)),
                    )
                ),
                "M-INFO-FIELDS",
            )
            await _observe(h, response_unit_env, "M-INFO-FIELDS")
        else:
            await _observe(h, response_unit_env, "M-INFO-VALID")
    await drain_active_slots(h)


@pytest.mark.random
@pytest.mark.scenario("S-RESET-CLEAR")
async def test_random_reset(response_unit_env, request):
    """Random occupied state and concurrent inputs around asynchronous reset."""
    rng = Random(_seed(request))
    h = ScenarioHarness(response_unit_env)
    ids = _ReqIds(rng)
    for _ in range(3):
        await h.reset()
        for _ in range(rng.randint(0, 6)):
            rid = ids.next()
            task = _rand_task(
                rng,
                rid,
                opcode=rng.choice((0x00, 0x07, 0x26, 0x1B, 0x42)),
                repl_snp=0,
            )
            if rng.getrandbits(1):
                inputs = CycleInputs(
                    s4=s4(
                        task,
                        dat=rng.getrandbits(1),
                        snp=rng.getrandbits(1),
                        compack=rng.getrandbits(1),
                        comp=rng.getrandbits(1),
                        is_miss=rng.getrandbits(1),
                    )
                )
            else:
                inputs = CycleInputs(
                    s6=s6(
                        task,
                        snp=rng.getrandbits(1),
                        data_0=rng.getrandbits(DATA_WIDTH),
                        data_1=rng.getrandbits(DATA_WIDTH),
                    )
                )
            await _drive(h, response_unit_env, inputs, "M-RESET-ASSERT")
        conc_s4 = _rand_task(
            rng, ids.next(), opcode=_rand_nonread_opcode(rng), repl_snp=0
        )
        conc_s6 = _rand_task(
            rng,
            ids.next(),
            opcode=rng.choice(READ_OPCODES),
            repl_snp=0,
        )
        concurrent = CycleInputs(
            s4=s4(conc_s4, dat=1, snp=1, compack=1, comp=1),
            s6=s6(
                conc_s6,
                snp=1,
                data_0=rng.getrandbits(DATA_WIDTH),
                data_1=rng.getrandbits(DATA_WIDTH),
            ),
            ready=ReadyLevels(
                txrsp=rng.getrandbits(1),
                txdat=rng.getrandbits(1),
                urgentRead=rng.getrandbits(1),
            ),
        )
        during, after = await h.async_reset(
            concurrent_inputs=concurrent,
            cycles=rng.choice((1, 2, 3)),
        )
        zero = ResponseUnitModel().outputs()
        response_unit_env.compare_snapshot(
            "M-RESET-CONCURRENT", expected=zero, actual=during
        )
        response_unit_env.compare_snapshot(
            "M-RESET-CONCURRENT", expected=zero, actual=after
        )
        assert during.txrsp == TxrspOut(chiOpcode=0x04)
        assert during.txdat == TxdatOut()
        assert during.urgentRead == UrgentOut()
        assert during.respinfo.valid_mask == 0
        assert all(
            slot == RespInfoOut() for slot in during.respinfo.slots
        )
        assert after.respinfo.valid_mask == 0
        fresh_rid = ids.next()
        fresh = _rand_task(
            rng,
            fresh_rid,
            opcode=_rand_nonread_opcode(rng),
            repl_snp=0,
        )
        await _drive(
            h,
            response_unit_env,
            CycleInputs(
                s4=s4(fresh, dat=1, snp=1, compack=1, comp=1)
            ),
            "M-RESET-RELEASE",
        )
        exp, act = await _observe(h, response_unit_env, "M-RESET-RELEASE")
        assert act.respinfo.valid_mask == 0x1
        assert act.respinfo.slot(0).reqID == fresh_rid
        assert act.txrsp.valid == 1
        await drain_active_slots(h)
