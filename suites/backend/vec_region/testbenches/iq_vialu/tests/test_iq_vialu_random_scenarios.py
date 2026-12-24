"""Constrained-random real-DUT scenarios with independent expectations.

Each node is seeded from the run seed (``run_seed`` fixture, which reads the
same value the native fixture passes to ``xsp.XSeed``).  Randomization only
varies legal payload values or the legal identity/age of an already directed
occupancy sequence; the expected answer still comes from the accepted
specification and the independent input history, never from the observed DUT
output.  These nodes add input/history space on top of the key directed cases;
they do not replace them.
"""

import random

import pytest


# Issue payload fields the specification documents as passing through unchanged
# to the issue request (C-ENQ-ACCEPT observation list and OB-ISSUE-PAYLOAD).
# ``imm`` is compared separately because only its low five bits are exported.
_DEQ_FIELD_MAP = {
    "fuType": "deq_bits_fuType",
    "opcode": "deq_bits_opcode",
    "robIdx_flag": "deq_bits_robIdx_flag",
    "robIdx_value": "deq_bits_robIdx_value",
    "robIdx_isFormer": "deq_bits_robIdx_isFormer",
    "uopIdx": "deq_bits_uopIdx",
    "chanelIdx": "deq_bits_chanelIdx",
    "psrc_0": "deq_bits_psrc_0",
    "psrc_1": "deq_bits_psrc_1",
    "psrc_2": "deq_bits_psrc_2",
    "pdest": "deq_bits_pdest",
    "latency": "deq_bits_latency",
    "vm": "deq_bits_vm",
    "src12Rev": "deq_bits_src12Rev",
    "vpWen": "deq_bits_vpWen",
    "v0Wen": "deq_bits_v0Wen",
    "pdestV0": "deq_bits_pdestV0",
    "vxsatWen": "deq_bits_vxsatWen",
}

_WAKE_SLOTS = {"gp": 9, "fp": 7, "v0": 7, "vl": 1, "vp": 7}
_SRC_TYPE = {"gp": 0x1, "fp": 0x2, "vp": 0x4}


def _payload(robIdx_value, uopIdx=0, imm=None, ready=True, **overrides):
    """Build a legal enqueue payload with all scalar/vector sources known."""
    payload = {
        "robIdx_flag": 0,
        "robIdx_value": robIdx_value,
        "robIdx_isFormer": 0,
        "uopIdx": uopIdx,
        "fuType": 0x1,
        "opcode": 0x2,
        "chanelIdx": 0,
        "pdest": 0x11,
        "pdestV0": 0,
        "psrc_0": 0x21,
        "psrc_1": 0x22,
        "psrc_2": 0x23,
        "latency": 0,
        "imm": robIdx_value if imm is None else imm,
        "vm": 0,
        "src12Rev": 0,
        "vpWen": 0,
        "v0Wen": 0,
        "vxsatWen": 0,
        "srcType_0": 0,
        "srcType_1": 0,
        "srcType_2": 0,
        "v0Ren": 0,
        "vlRen": 0,
        "srcState_0": 1 if ready else 0,
        "srcState_1": 1,
        "srcState_2": 1,
        "srcStateV0": 1,
        "srcStateVl": 1,
    }
    if not ready:
        payload["srcType_0"] = 0x1
    payload.update(overrides)
    return payload


def _identity(snapshot):
    return (
        snapshot.get("deq_bits_robIdx_flag"),
        snapshot.get("deq_bits_robIdx_value"),
        snapshot.get("deq_bits_robIdx_isFormer"),
        snapshot.get("deq_bits_uopIdx"),
    )


def _expect_payload(payload, snapshot):
    for name, field in _DEQ_FIELD_MAP.items():
        assert snapshot.get(field) == payload[name], (
            f"issue field {name}: expected {payload[name]!r} "
            f"observed {snapshot.get(field)!r} at tick {snapshot.tick}"
        )
    expected_imm = payload["imm"] & 0x1F
    assert snapshot.get("deq_bits_imm") == expected_imm, (
        f"issue field imm[4:0]: expected {expected_imm!r} "
        f"observed {snapshot.get('deq_bits_imm')!r} at tick {snapshot.tick}"
    )


def _flush_plan(value=0, flag=0, is_former=0, level=0):
    return {
        "flush_valid": 1,
        "flush_level": level,
        "flush_robIdx_flag": flag,
        "flush_robIdx_value": value,
        "flush_robIdx_isFormer": is_former,
    }


def _wake(category, slot, pdest, delay=None):
    """Build a raw wakeup plan for one of the five wakeup classes."""
    if category == "vl":
        plan = {"wakeup_vl_wen": 1, "wakeup_vl_pdest": pdest}
    else:
        plan = {
            f"wakeup_{category}_{slot}_wen": 1,
            f"wakeup_{category}_{slot}_pdest": pdest,
        }
        if delay is not None:
            plan[f"wakeup_{category}_{slot}_delay"] = delay
    return plan


def _issue_edges(snapshots):
    return [
        (index, _identity(snapshot))
        for index, snapshot in enumerate(snapshots)
        if snapshot.deq_valid
    ]


def _random_payload_fields(rng):
    """Random legal values for the pass-through payload fields."""
    return {
        "fuType": rng.randrange(0, 1 << 32),
        "opcode": rng.randrange(0, 1 << 12),
        "chanelIdx": rng.randrange(0, 8),
        "psrc_0": rng.randrange(0, 256),
        "psrc_1": rng.randrange(0, 256),
        "psrc_2": rng.randrange(0, 256),
        "pdest": rng.randrange(0, 256),
        "latency": rng.randrange(0, 8),
        "imm": rng.randrange(0, 1 << 32),
        "vm": rng.randrange(0, 2),
        "src12Rev": rng.randrange(0, 2),
        "pdestV0": rng.randrange(0, 32),
        "vxsatWen": rng.randrange(0, 2),
    }


@pytest.mark.random
@pytest.mark.scenario("S-ENQ-ACCEPT-SINGLE")
async def test_random_enq_accept_single_payload(iq_vialu__env, iq_vialu__run_seed):
    """R-ENQ-ACCEPT: many legal single-port payloads accepted and issued once.

    The directed case fixes one payload; this one varies every pass-through
    field over its legal width for several identities.  Expected identity and
    payload come from the independent input history (C-ENQ-ACCEPT), so a wrong
    width/field wiring would differ.  Each iteration flushes its entry.
    """
    env = iq_vialu__env
    run_seed = iq_vialu__run_seed
    rng = random.Random(run_seed ^ 0x51A7)
    for _ in range(8):
        rob = rng.randrange(1, 256)
        uop = rng.randrange(0, 8)
        payload = _payload(rob, uopIdx=uop, **_random_payload_fields(rng))
        plans = [env.enq_plan(0, payload), {}, {}, _flush_plan(), {}]
        visible = await env.play(plans)

        assert visible[1].valid_num == 1
        assert visible[1].deq_valid == 1
        assert _identity(visible[1]) == (0, rob, 0, uop)
        _expect_payload(payload, visible[1])
        assert visible[2].deq_valid == 0, "issued entry must not be re-selected"
        assert visible[4].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-ENQ-ACCEPT-DUAL")
async def test_random_enq_accept_dual_payload(iq_vialu__env, iq_vialu__run_seed):
    """R-ENQ-ACCEPT: many legal same-edge dual payloads, both accepted.

    Two distinguishable random payloads are offered on the same edge; each must
    be accepted and issued exactly once with its own payload and no identity
    crossover (C-ENQ-ACCEPT / S-ENQ-ACCEPT-DUAL).
    """
    env = iq_vialu__env
    run_seed = iq_vialu__run_seed
    rng = random.Random(run_seed ^ 0x0D0A)
    for _ in range(6):
        rob_0 = rng.randrange(1, 128)
        rob_1 = rng.randrange(128, 256)
        uop_0 = rng.randrange(0, 8)
        uop_1 = rng.randrange(0, 8)
        payload_0 = _payload(rob_0, uopIdx=uop_0, **_random_payload_fields(rng))
        payload_1 = _payload(rob_1, uopIdx=uop_1, **_random_payload_fields(rng))
        expected = {(0, rob_0, 0, uop_0): payload_0, (0, rob_1, 0, uop_1): payload_1}
        pair = dict(env.enq_plan(0, payload_0))
        pair.update(env.enq_plan(1, payload_1))
        visible = await env.play([pair, {}, {}, {}, _flush_plan(), {}])

        issues = _issue_edges(visible)
        assert len(issues) == 2
        seen = set()
        for index, identity in issues:
            assert identity in expected, f"unexpected issued identity {identity}"
            assert identity not in seen, f"identity {identity} issued twice"
            seen.add(identity)
            _expect_payload(expected[identity], visible[index])
        assert seen == set(expected)
        assert visible[3].valid_num == 2
        assert visible[5].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-ENQ-IMM-LOW5")
async def test_random_imm_low5(iq_vialu__env, iq_vialu__run_seed):
    """R-ENQ-IMM-TRUNC: random 32-bit imm keeps only the low five bits.

    Each legal payload carries a random 32-bit ``imm`` whose high bits vary;
    the issued ``out_deq_0_bits_imm`` must equal ``imm[4:0]`` and the high 27
    bits stay unobservable (declared residual).
    """
    env = iq_vialu__env
    run_seed = iq_vialu__run_seed
    rng = random.Random(run_seed ^ 0x1B17)
    for _ in range(8):
        rob = rng.randrange(1, 256)
        imm = rng.randrange(0, 1 << 32)
        payload = _payload(rob, imm=imm)
        visible = await env.play([env.enq_plan(0, payload), {}, _flush_plan(), {}])
        assert visible[1].deq_valid == 1
        assert _identity(visible[1]) == (0, rob, 0, 0)
        assert visible[1].get("deq_bits_imm") == (imm & 0x1F)
        assert visible[3].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-WAKEUP-SRCSTATE")
async def test_random_wakeup_srcstate(iq_vialu__env, iq_vialu__run_seed):
    """R-WAKEUP-SRCSTATE: random class/slot match and mismatch behaviour.

    For each iteration a random wakeup class and slot is chosen and matched (or
    deliberately mismatched) against a not-ready source.  A matching wakeup must
    enable issue on the next edge; an unmatched wakeup must not.  A final
    ready-at-enqueue control must issue immediately.
    """
    env = iq_vialu__env
    run_seed = iq_vialu__run_seed
    rng = random.Random(run_seed ^ 0x2C0C)
    categories = ("gp", "fp", "vp", "v0", "vl")
    for index in range(10):
        rob = 0x40 + index
        uop = rng.randrange(0, 8)
        category = rng.choice(categories)
        slot = rng.randrange(0, _WAKE_SLOTS[category])
        matched = rng.random() < 0.7
        if category in ("gp", "fp", "vp"):
            limit = 128 if category == "vp" else 256
            psrc = rng.randrange(0, limit)
            pdest = psrc if matched else (psrc + 1) % limit
            payload = _payload(rob, uopIdx=uop, psrc_0=psrc, ready=False,
                               srcType_0=_SRC_TYPE[category])
            wake = _wake(category, slot, pdest)
        elif category == "v0":
            psrc = rng.randrange(0, 32)
            pdest = psrc if matched else (psrc + 1) % 32
            payload = _payload(rob, uopIdx=uop, psrcV0=psrc, ready=True,
                               srcStateV0=0, v0Ren=1)
            wake = _wake(category, slot, pdest)
        else:  # vl
            psrc = rng.randrange(0, 32)
            pdest = psrc if matched else (psrc + 1) % 32
            payload = _payload(rob, uopIdx=uop, psrcVl=psrc, ready=True,
                               srcStateVl=0, vlRen=1)
            wake = _wake(category, slot, pdest)

        visible = await env.play([env.enq_plan(0, payload), {}, wake, {},
                                  _flush_plan(), {}])
        assert visible[1].deq_valid == 0, "unready entry must wait"
        if matched:
            assert visible[2].deq_valid == 1, (
                f"matched {category} wakeup must enable issue"
            )
            assert _identity(visible[2]) == (0, rob, 0, uop)
        else:
            assert visible[2].deq_valid == 0, (
                f"unmatched {category} wakeup must not make the entry ready"
            )
        assert visible[5].valid_num == 0

    ready_payload = _payload(0x60, uopIdx=rng.randrange(0, 8),
                             **_random_payload_fields(rng))
    visible = await env.play([env.enq_plan(0, ready_payload), {}, {},
                              _flush_plan(), {}])
    assert visible[1].deq_valid == 1, "enqueue-ready entry must issue immediately"
    _expect_payload(ready_payload, visible[1])
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-WAKEUP-BYPASS")
async def test_random_wakeup_bypass_metadata(iq_vialu__env, iq_vialu__run_seed):
    """R-WAKEUP-BYPASS: random class, slot and fp/vp delay metadata.

    The directed cases pin a few slots/delays; this one varies the physical
    wakeup slot and the fp/vp input delay over 0..3.  Expected delay is the
    documented rule (gp fixed 3; fp/vp next-cycle ``min(delay+1, 3)``) and
    ``bypassSource_0_idx`` equals the driven slot.  Unwoken sources stay at 0.
    """
    env = iq_vialu__env
    run_seed = iq_vialu__run_seed
    rng = random.Random(run_seed ^ 0x3D3D)
    for index in range(10):
        rob = 0x70 + index
        uop = rng.randrange(0, 8)
        category = rng.choice(("gp", "fp", "vp"))
        slot = rng.randrange(0, _WAKE_SLOTS[category])
        limit = 128 if category == "vp" else 256
        psrc = rng.randrange(0, limit)
        payload = _payload(rob, uopIdx=uop, psrc_0=psrc, ready=False,
                           vpWen=1, latency=1, srcType_0=_SRC_TYPE[category])
        if category == "gp":
            wake = _wake(category, slot, psrc)
            expected_delay = 3
        else:
            delay = rng.randrange(0, 4)
            wake = _wake(category, slot, psrc, delay=delay)
            expected_delay = min(delay + 1, 3)
        wake["busy_read_vp"] = 1 << (1 + 4)  # hold the entry one edge, latency=1
        visible = await env.play([env.enq_plan(0, payload), {}, wake, {},
                                  _flush_plan(), {}])
        assert visible[2].deq_valid == 0, "busy bit must block the woken entry"
        snapshot = visible[3]
        assert snapshot.deq_valid == 1
        assert _identity(snapshot) == (0, rob, 0, uop)
        assert snapshot.get("deq_bits_bypassDelay_0") == expected_delay, (
            f"{category} delay expected {expected_delay} at tick {snapshot.tick}"
        )
        assert snapshot.get("deq_bits_bypassSource_0_idx") == slot
        assert snapshot.get("deq_bits_bypassSource_1_idx") == 0
        assert snapshot.get("deq_bits_bypassSource_2_idx") == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-BUSY-BLOCK")
@pytest.mark.scenario("S-BUSY-WRITE")
async def test_random_busy_latency_block_and_write(iq_vialu__env, iq_vialu__run_seed):
    """R-BUSY-BLOCK / R-BUSY-WRITE: random latency and vp/v0 channel.

    A not-ready vp- or v0-enabled entry (fuType guard clear) is woken on the
    same edge the matching busy read bit ``latency+4`` is set; the next edge
    clears it.  Expected: blocked while set, released when clear, and on the
    issue edge the matching write is valid with ``bits = latency+3`` while the
    other channel stays zero.  Latency is drawn from the full 0..7 range.
    """
    env = iq_vialu__env
    run_seed = iq_vialu__run_seed
    rng = random.Random(run_seed ^ 0x4E4E)
    for index in range(10):
        rob = 0x08 + index
        uop = rng.randrange(0, 8)
        latency = rng.randrange(0, 8)
        kind = rng.choice(("vp", "v0"))
        psrc = rng.randrange(0, 256)
        payload = _payload(rob, uopIdx=uop, psrc_0=psrc, ready=False,
                           latency=latency, srcType_0=0x1)
        payload["vpWen" if kind == "vp" else "v0Wen"] = 1
        gp_slot = rng.randrange(0, 9)
        wake = {f"wakeup_gp_{gp_slot}_wen": 1,
                f"wakeup_gp_{gp_slot}_pdest": psrc}
        busy_field = "busy_read_vp" if kind == "vp" else "busy_read_v0"
        wake[busy_field] = 1 << (latency + 4)
        visible = await env.play([env.enq_plan(0, payload), {}, wake, {}, {},
                                  _flush_plan(), {}])
        assert visible[2].deq_valid == 0, "busy bit must block the woken entry"
        snapshot = visible[3]
        assert snapshot.deq_valid == 1, "busy clear must release the entry"
        assert _identity(snapshot) == (0, rob, 0, uop)
        assert snapshot.get("deq_bits_latency") == latency
        if kind == "vp":
            assert snapshot.get("busy_write_vp_valid") == 1
            assert snapshot.get("busy_write_vp_bits") == latency + 3
            assert snapshot.get("busy_write_v0_valid") == 0
        else:
            assert snapshot.get("busy_write_v0_valid") == 1
            assert snapshot.get("busy_write_v0_bits") == latency + 3
            assert snapshot.get("busy_write_vp_valid") == 0
        assert visible[6].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-ISSUE-ONCE")
async def test_random_issue_once_no_duplicate(iq_vialu__env, iq_vialu__run_seed):
    """R-ISSUE-ONCE: a randomly loaded ready entry issues once over four edges.

    The directed case pins one payload; this one varies every pass-through
    field.  Expected: exactly one issue carrying that identity/payload, then
    three further edges with no re-selection until the bounded flush settles it.
    """
    env = iq_vialu__env
    run_seed = iq_vialu__run_seed
    rng = random.Random(run_seed ^ 0x5F5F)
    for _ in range(6):
        rob = rng.randrange(1, 256)
        uop = rng.randrange(0, 8)
        payload = _payload(rob, uopIdx=uop, **_random_payload_fields(rng))
        visible = await env.play([env.enq_plan(0, payload), {}, {}, {}, {},
                                  _flush_plan(), {}])
        assert visible[1].deq_valid == 1
        assert _identity(visible[1]) == (0, rob, 0, uop)
        _expect_payload(payload, visible[1])
        for snapshot in visible[2:5]:
            assert snapshot.deq_valid == 0, (
                f"duplicate issue at tick {snapshot.tick}"
            )
        assert visible[6].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-FLUSH")
async def test_random_flush_point_survivors(iq_vialu__env, iq_vialu__run_seed):
    """R-FLUSH: random robIdx history cleared after a random flush point.

    Three legally accepted not-ready entries (distinct robIdx values, same
    flag) are flushed at a random point.  Expected survivors are exactly the
    entries with ``robIdx_value <= point`` (documented after-point clear).  A
    final flush at 0 settles every positive-robIdx survivor.
    """
    env = iq_vialu__env
    run_seed = iq_vialu__run_seed
    rng = random.Random(run_seed ^ 0x6A6A)
    for iteration in range(4):
        values = rng.sample(range(1, 256), 3)
        point = rng.choice([0, sorted(values)[1], sorted(values)[2]])
        entries = [_payload(value, uopIdx=(iteration + offset) % 8, ready=False)
                   for offset, value in enumerate(values)]
        plans = []
        for entry in entries:
            plans += [env.enq_plan(0, entry), {}]
        plans += [_flush_plan(value=point), {}, _flush_plan(value=0), {}]
        visible = await env.play(plans)
        survivors = sum(1 for value in values if value <= point)
        assert visible[7].valid_num == survivors, (
            f"flush point {point} values {sorted(values)} expected "
            f"{survivors} survivors, observed {visible[7].valid_num}"
        )
        assert visible[9].valid_num == 0
    summary = await env.finish(require_empty=True)
    assert summary["outstanding"] == 0
