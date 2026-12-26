"""Scenario implementations for active MemTrigger verification scenarios.

Every test here drives the registered native DUTMemTrigger through the stable
MemTriggerEnv transaction API (issue -> driver acceptance and CombStable ->
single monitor snapshot -> independent checker comparison -> bounded finish
reconciliation).  Scenario tags refer to the active scenarios in
ut_project/docs/spec/verification/MemTrigger.md.

Expected values come from the independent checker formulas derived from the
verification specification, never from the actual DUT output.  Each sample is
compared bit-exactly after combinational stability and settled by env.finish()
with a conserved ledger.

Open/gap items stay open and are not turned into PASS here:
- S-ACTION-BP-ENABLED is deferred because documentation says breakpoint action
  4'h0 while RTL emits 4'hA.
- triggerVaddr/triggerMask are not exported by MemTrigger (out-of-domain).
- All oracle bases remain inferred/open (document_mode=derive).
"""

from __future__ import annotations

import pytest

from env import MemTriggerTransaction, TriggerSlot

VADDR_MAX = (1 << 50) - 1


def _slot(**overrides) -> TriggerSlot:
    """Build a legal trigger slot; defaults are a scalar EQ hit action=4'h1."""
    defaults = {
        "match_type": 0,
        "select": 0,
        "timing": 0,
        "action": 1,
        "chain": 0,
        "load": 1,
        "tdata2": 0,
    }
    defaults.update(overrides)
    return TriggerSlot(**defaults)


def _slots_with(*entries):
    slots = [TriggerSlot() for _ in range(4)]
    for index, slot in entries:
        slots[index] = slot
    return tuple(slots)


def _txn(
    slots=None,
    enables=(0, 0, 0, 0),
    *,
    debug_mode=0,
    bp_exp=0,
    vaddr=0,
    vector=0,
    mask=0,
    is_prf=0,
) -> MemTriggerTransaction:
    if slots is None:
        slots = tuple(TriggerSlot() for _ in range(4))
    return MemTriggerTransaction(
        slots=tuple(slots),
        t_enable_vec=tuple(enables),
        debug_mode=debug_mode,
        trigger_can_raise_bp_exp=bp_exp,
        vaddr=vaddr,
        is_vector_unit_stride=vector,
        mask=mask,
        is_prf=is_prf,
    )


def _scalar_txn(
    *,
    match_type=0,
    slot_index=0,
    action=1,
    load=1,
    select=0,
    chain=0,
    timing=0,
    tdata2=0,
    vaddr=0,
    debug_mode=0,
    is_prf=0,
    bp_exp=0,
    enable=True,
) -> MemTriggerTransaction:
    slot = _slot(
        match_type=match_type,
        select=select,
        timing=timing,
        action=action,
        chain=chain,
        load=load,
        tdata2=tdata2,
    )
    enables = [0, 0, 0, 0]
    if enable:
        enables[slot_index] = 1
    return _txn(
        slots=_slots_with((slot_index, slot)),
        enables=tuple(enables),
        debug_mode=debug_mode,
        bp_exp=bp_exp,
        vaddr=vaddr,
        vector=0,
        mask=0,
        is_prf=is_prf,
    )


def _vector_txn(
    *,
    slot_index=0,
    action=1,
    load=1,
    select=0,
    chain=0,
    timing=0,
    tdata2=0x1200,
    vaddr=0x1204,
    mask=0x0001,
    debug_mode=0,
    is_prf=0,
    bp_exp=0,
    enable=True,
) -> MemTriggerTransaction:
    slot = _slot(
        match_type=0,
        select=select,
        timing=timing,
        action=action,
        chain=chain,
        load=load,
        tdata2=tdata2,
    )
    enables = [0, 0, 0, 0]
    if enable:
        enables[slot_index] = 1
    return _txn(
        slots=_slots_with((slot_index, slot)),
        enables=tuple(enables),
        debug_mode=debug_mode,
        bp_exp=bp_exp,
        vaddr=vaddr,
        vector=1,
        mask=mask,
        is_prf=is_prf,
    )


def _assert_snapshot_matches_request(snapshot, transaction) -> None:
    """Check that the sampled all-port snapshot carries the accepted request."""
    assert snapshot.vaddr == transaction.vaddr
    assert snapshot.is_vector_unit_stride == transaction.is_vector_unit_stride
    assert snapshot.mask == transaction.mask
    assert snapshot.is_prf == transaction.is_prf
    assert snapshot.debug_mode == transaction.debug_mode
    assert snapshot.trigger_can_raise_bp_exp == transaction.trigger_can_raise_bp_exp
    assert len(snapshot.slots) == 4
    for index, (actual, expected) in enumerate(
        zip(snapshot.slots, transaction.slots)
    ):
        assert actual.match_type == expected.match_type, f"slot {index} matchType"
        assert actual.select == expected.select, f"slot {index} select"
        assert actual.timing == expected.timing, f"slot {index} timing"
        assert actual.action == expected.action, f"slot {index} action"
        assert actual.chain == expected.chain, f"slot {index} chain"
        assert actual.load == expected.load, f"slot {index} load"
        assert actual.tdata2 == expected.tdata2, f"slot {index} tdata2"
        assert actual.enable == transaction.t_enable_vec[index], (
            f"slot {index} tEnable"
        )


def _assert_conserved(summary, *, count: int) -> None:
    ledger = summary["ledger"]
    assert ledger["offered"] == count
    assert ledger["issued"] == count
    assert ledger["accepted"] == count
    assert ledger["observed"] == count
    assert ledger["checked"] == count
    assert ledger["completed"] == count
    assert ledger["open"] == 0
    checker = summary["checker"]
    assert checker["checked"] == count
    assert checker["passed"] == count
    assert checker["failed"] == 0
    assert checker["open"] == 0


async def _apply_sample(env, transaction, expected, label):
    """Drive, sample and independently compare one sample of the batch."""
    result = await env.apply(transaction)
    assert result.checked is True, f"{label}: no checked comparison recorded"
    assert result.passed is True, f"{label}: comparison did not pass"
    assert result.open is False, f"{label}: outcome unexpectedly open"
    assert result.expected == expected, (
        f"{label}: independent expected 0x{result.expected:X} != "
        f"0x{expected:X}"
    )
    assert result.actual == expected, (
        f"{label}: DUT triggerAction 0x{result.actual:X} != 0x{expected:X}"
    )
    _assert_snapshot_matches_request(env.last_snapshot, transaction)
    return result


async def _apply_samples(env, samples) -> None:
    """Apply every (label, transaction, expected) sample and settle the batch."""
    assert samples, "batch must declare at least one legal sample"
    count = 0
    for label, transaction, expected in samples:
        await _apply_sample(env, transaction, expected, label)
        count += 1
    assert count == len(samples)
    summary = await env.finish()
    _assert_conserved(summary, count=count)
    assert env.monitor.captured_count == count


@pytest.mark.api
@pytest.mark.scenario("S-SCALAR-MATCH-GE")
async def test_template_scalar_match_ge(env):
    """Scalar matchType=2: hit when vaddr>=tdata2[49:0], else no action."""
    await _apply_samples(
        env,
        [
            (
                "ge below",
                _scalar_txn(match_type=2, tdata2=0x20, vaddr=0x1F),
                0xF,
            ),
            (
                "ge equal",
                _scalar_txn(match_type=2, tdata2=0x20, vaddr=0x20),
                0x1,
            ),
            (
                "ge above",
                _scalar_txn(match_type=2, tdata2=0x20, vaddr=0x21),
                0x1,
            ),
            (
                "ge zero endpoint",
                _scalar_txn(match_type=2, tdata2=0, vaddr=0),
                0x1,
            ),
            (
                "ge max below",
                _scalar_txn(match_type=2, tdata2=VADDR_MAX, vaddr=VADDR_MAX - 1),
                0xF,
            ),
            (
                "ge max equal",
                _scalar_txn(match_type=2, tdata2=VADDR_MAX, vaddr=VADDR_MAX),
                0x1,
            ),
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-SCALAR-MATCH-LT")
async def test_template_scalar_match_lt(env):
    """Scalar matchType=3: hit when vaddr<tdata2[49:0], else no action."""
    await _apply_samples(
        env,
        [
            (
                "lt below",
                _scalar_txn(match_type=3, tdata2=0x20, vaddr=0x1F),
                0x1,
            ),
            (
                "lt equal",
                _scalar_txn(match_type=3, tdata2=0x20, vaddr=0x20),
                0xF,
            ),
            (
                "lt above",
                _scalar_txn(match_type=3, tdata2=0x20, vaddr=0x21),
                0xF,
            ),
            (
                "lt zero endpoint",
                _scalar_txn(match_type=3, tdata2=0, vaddr=0),
                0xF,
            ),
            (
                "lt max below",
                _scalar_txn(match_type=3, tdata2=VADDR_MAX, vaddr=VADDR_MAX - 1),
                0x1,
            ),
            (
                "lt max equal",
                _scalar_txn(match_type=3, tdata2=VADDR_MAX, vaddr=VADDR_MAX),
                0xF,
            ),
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-SCALAR-MATCH-NAPOT")
async def test_template_scalar_match_napot(env):
    """Scalar matchType=1 (NAPOT) never matches per the inferred spec branch."""
    await _apply_samples(
        env,
        [
            (
                "napot equal",
                _scalar_txn(match_type=1, tdata2=0x20, vaddr=0x20),
                0xF,
            ),
            (
                "napot below",
                _scalar_txn(match_type=1, tdata2=0x20, vaddr=0x1F),
                0xF,
            ),
            (
                "napot above",
                _scalar_txn(match_type=1, tdata2=0x20, vaddr=0x21),
                0xF,
            ),
            (
                "napot zero",
                _scalar_txn(match_type=1, tdata2=0, vaddr=0),
                0xF,
            ),
            (
                "napot max",
                _scalar_txn(match_type=1, tdata2=VADDR_MAX, vaddr=VADDR_MAX),
                0xF,
            ),
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-SCALAR-MATCH-HIGHBITS")
async def test_template_scalar_match_highbits(env):
    """Scalar compare ignores tdata2[63:50]; high-zero/nonzero pair match."""
    samples = []
    for match_type in (0, 2, 3):
        for high in (0, 1 << 50, 1 << 63):
            equal_expected = 0x1 if match_type in (0, 2) else 0xF
            below_expected = 0x1 if match_type == 3 else 0xF
            samples.append(
                (
                    f"matchType={match_type} high=0x{high:X} equal",
                    _scalar_txn(match_type=match_type, tdata2=0x20 | high, vaddr=0x20),
                    equal_expected,
                )
            )
            samples.append(
                (
                    f"matchType={match_type} high=0x{high:X} below",
                    _scalar_txn(match_type=match_type, tdata2=0x20 | high, vaddr=0x1F),
                    below_expected,
                )
            )
    await _apply_samples(env, samples)


@pytest.mark.api
@pytest.mark.scenario("S-SCALAR-SUPPRESS-SELECT")
async def test_template_scalar_suppress_select(env):
    """select=1 suppresses a scalar match; select=0 control hits."""
    await _apply_samples(
        env,
        [
            (
                "select control 0",
                _scalar_txn(select=0, tdata2=0x20, vaddr=0x20),
                0x1,
            ),
            (
                "select suppress 1",
                _scalar_txn(select=1, tdata2=0x20, vaddr=0x20),
                0xF,
            ),
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-SCALAR-SUPPRESS-ISPRF")
async def test_template_scalar_suppress_isprf(env):
    """isPrf=1 suppresses a scalar match; isPrf=0 control hits."""
    await _apply_samples(
        env,
        [
            (
                "isPrf control 0",
                _scalar_txn(is_prf=0, tdata2=0x20, vaddr=0x20),
                0x1,
            ),
            (
                "isPrf suppress 1",
                _scalar_txn(is_prf=1, tdata2=0x20, vaddr=0x20),
                0xF,
            ),
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-SCALAR-SUPPRESS-TENABLE")
async def test_template_scalar_suppress_tenable(env):
    """tEnable_i=0 suppresses a scalar match; tEnable_i=1 control hits."""
    await _apply_samples(
        env,
        [
            (
                "tEnable control 1",
                _scalar_txn(enable=True, tdata2=0x20, vaddr=0x20),
                0x1,
            ),
            (
                "tEnable suppress 0",
                _scalar_txn(enable=False, tdata2=0x20, vaddr=0x20),
                0xF,
            ),
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-SCALAR-SUPPRESS-LOAD")
async def test_template_scalar_suppress_load(env):
    """load_i=0 suppresses a scalar match; load_i=1 control hits."""
    await _apply_samples(
        env,
        [
            (
                "load control 1",
                _scalar_txn(load=1, tdata2=0x20, vaddr=0x20),
                0x1,
            ),
            (
                "load suppress 0",
                _scalar_txn(load=0, tdata2=0x20, vaddr=0x20),
                0xF,
            ),
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-VEC-MATCH-MASK-BITS")
async def test_template_vector_match_mask_bits(env):
    """Vector selected mask bit 1 hits; selected bit 0 (even others 1) misses."""
    samples = []
    for select_bit in range(16):
        tdata2 = 0x1200 | select_bit
        for mask, expected, label in (
            (1 << select_bit, 0x1, "selected-bit-1"),
            (0x0000, 0xF, "mask-zero"),
            (0xFFFF, 0x1, "mask-all-one"),
            (0xFFFF ^ (1 << select_bit), 0xF, "selected-bit-0"),
        ):
            samples.append(
                (
                    f"vec select_bit={select_bit} {label}",
                    _vector_txn(tdata2=tdata2, mask=mask),
                    expected,
                )
            )
    await _apply_samples(env, samples)


@pytest.mark.api
@pytest.mark.scenario("S-VEC-MISMATCH-HIGH60-TRUNC")
async def test_template_vector_mismatch_high60_trunc(env):
    """Vector high-60 mismatch/truncation yields 4'hF; positive control 4'h1."""
    await _apply_samples(
        env,
        [
            (
                "vec high60 control",
                _vector_txn(tdata2=0x1200, vaddr=0x1204, mask=0x0001),
                0x1,
            ),
            (
                "vec tdata2 bit50 nonzero",
                _vector_txn(tdata2=0x1200 | (1 << 50), vaddr=0x1204, mask=0x0001),
                0xF,
            ),
            (
                "vec tdata2 bit63 nonzero",
                _vector_txn(tdata2=0x1200 | (1 << 63), vaddr=0x1204, mask=0x0001),
                0xF,
            ),
            (
                "vec vaddr bit4 mismatch",
                _vector_txn(tdata2=0x1200, vaddr=0x1204 ^ (1 << 4), mask=0x0001),
                0xF,
            ),
            (
                "vec vaddr bit49 mismatch",
                _vector_txn(tdata2=0x1200, vaddr=0x1204 ^ (1 << 49), mask=0x0001),
                0xF,
            ),
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-VEC-MISMATCH-MASK")
async def test_template_vector_mismatch_mask(env):
    """Vector selected mask bit 0 or mask zero misses; selected bit 1 hits."""
    samples = []
    for select_bit in range(16):
        tdata2 = 0x1200 | select_bit
        samples.append(
            (
                f"vec miss select_bit={select_bit} mask-zero",
                _vector_txn(tdata2=tdata2, mask=0),
                0xF,
            )
        )
        samples.append(
            (
                f"vec miss select_bit={select_bit} selected-bit-0",
                _vector_txn(tdata2=tdata2, mask=0xFFFF ^ (1 << select_bit)),
                0xF,
            )
        )
        samples.append(
            (
                f"vec control select_bit={select_bit} selected-bit-1",
                _vector_txn(tdata2=tdata2, mask=1 << select_bit),
                0x1,
            )
        )
    await _apply_samples(env, samples)


@pytest.mark.api
@pytest.mark.scenario("S-VEC-SUPPRESS-SELECT")
async def test_template_vector_suppress_select(env):
    """select=1 suppresses a vector match; select=0 control hits."""
    await _apply_samples(
        env,
        [
            ("vec select control 0", _vector_txn(select=0), 0x1),
            ("vec select suppress 1", _vector_txn(select=1), 0xF),
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-VEC-SUPPRESS-DEBUGMODE")
async def test_template_vector_suppress_debugmode(env):
    """debugMode=1 suppresses all vector slots; debugMode=0 control hits."""
    slot = _slot(match_type=0, action=1, load=1, tdata2=0x1200)
    slots = (slot, slot, slot, slot)
    control = _txn(
        slots=slots,
        enables=(1, 1, 1, 1),
        debug_mode=0,
        vaddr=0x1204,
        vector=1,
        mask=0x0001,
    )
    suppressed = _txn(
        slots=slots,
        enables=(1, 1, 1, 1),
        debug_mode=1,
        vaddr=0x1204,
        vector=1,
        mask=0x0001,
    )
    await _apply_samples(
        env,
        [
            ("vec debugMode control 0", control, 0x1),
            ("vec debugMode suppress 1", suppressed, 0xF),
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-VEC-SUPPRESS-TENABLE")
async def test_template_vector_suppress_tenable(env):
    """tEnable_i=0 suppresses a vector match; tEnable_i=1 control hits."""
    await _apply_samples(
        env,
        [
            ("vec tEnable control 1", _vector_txn(enable=True), 0x1),
            ("vec tEnable suppress 0", _vector_txn(enable=False), 0xF),
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-VEC-SUPPRESS-LOAD")
async def test_template_vector_suppress_load(env):
    """load_i=0 suppresses a vector match; load_i=1 control hits."""
    await _apply_samples(
        env,
        [
            ("vec load control 1", _vector_txn(load=1), 0x1),
            ("vec load suppress 0", _vector_txn(load=0), 0xF),
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-CHAIN-SELF")
async def test_template_chain_self(env):
    """Each slot 0..3 with chain_i=1 is blocked; chain_i=0 control hits."""
    samples = []
    for slot_index in range(4):
        samples.append(
            (
                f"slot {slot_index} chain=1",
                _scalar_txn(
                    slot_index=slot_index, chain=1, tdata2=0x20, vaddr=0x20
                ),
                0xF,
            )
        )
        samples.append(
            (
                f"slot {slot_index} chain=0 control",
                _scalar_txn(
                    slot_index=slot_index, chain=0, tdata2=0x20, vaddr=0x20
                ),
                0x1,
            )
        )
    await _apply_samples(env, samples)


@pytest.mark.api
@pytest.mark.scenario("S-CHAIN-RAW-NOT-CANFIRE")
async def test_template_chain_raw_not_canfire(env):
    """Downstream slot gates on previous raw hit, not previous canFire."""
    samples = []
    for base in (0, 1):
        for upstream_hit in (False, True):
            slots = _slots_with(
                (
                    base,
                    _slot(
                        chain=1,
                        timing=0,
                        action=1,
                        load=1,
                        tdata2=0x40 if upstream_hit else 0x50,
                    ),
                ),
                (
                    base + 1,
                    _slot(
                        chain=1,
                        timing=0,
                        action=1,
                        load=1,
                        tdata2=0x40,
                    ),
                ),
                (
                    base + 2,
                    _slot(
                        chain=0,
                        timing=0,
                        action=1,
                        load=1,
                        tdata2=0x40,
                    ),
                ),
            )
            enables = [0, 0, 0, 0]
            enables[base] = 1
            enables[base + 1] = 1
            enables[base + 2] = 1
            samples.append(
                (
                    f"base={base} upstream_hit={upstream_hit} "
                    "middle_raw_hit_equal_timing",
                    _txn(slots=slots, enables=tuple(enables), vaddr=0x40),
                    0x1,
                )
            )
        middle_miss_slots = _slots_with(
            (base, _slot(chain=1, timing=0, action=1, load=1, tdata2=0x50)),
            (
                base + 1,
                _slot(chain=1, timing=0, action=1, load=1, tdata2=0x50),
            ),
            (
                base + 2,
                _slot(chain=0, timing=0, action=1, load=1, tdata2=0x40),
            ),
        )
        enables = [0, 0, 0, 0]
        enables[base] = 1
        enables[base + 1] = 1
        enables[base + 2] = 1
        samples.append(
            (
                f"base={base} middle raw miss",
                _txn(slots=middle_miss_slots, enables=tuple(enables), vaddr=0x40),
                0xF,
            )
        )
        timing_mismatch_slots = _slots_with(
            (base, _slot(chain=1, timing=0, action=1, load=1, tdata2=0x50)),
            (
                base + 1,
                _slot(chain=1, timing=0, action=1, load=1, tdata2=0x40),
            ),
            (
                base + 2,
                _slot(chain=0, timing=1, action=1, load=1, tdata2=0x40),
            ),
        )
        samples.append(
            (
                f"base={base} timing mismatch",
                _txn(
                    slots=timing_mismatch_slots,
                    enables=tuple(enables),
                    vaddr=0x40,
                ),
                0xF,
            )
        )
    await _apply_samples(env, samples)


@pytest.mark.api
@pytest.mark.scenario("S-ACTION-DMODE")
async def test_template_action_dmode(env):
    """Single and multi-slot firing action=4'h1 yield 4'h1 regardless of bpExp."""
    single = _scalar_txn(action=1, tdata2=0x20, vaddr=0x20, bp_exp=0)
    single_bp_exp_enabled = _scalar_txn(
        action=1, tdata2=0x20, vaddr=0x20, bp_exp=1
    )
    multi = _txn(
        slots=tuple(_slot(action=1, tdata2=0x20) for _ in range(4)),
        enables=(1, 1, 1, 1),
        bp_exp=0,
        vaddr=0x20,
    )
    partial = _txn(
        slots=(
            _slot(action=1, tdata2=0x20),
            _slot(action=1, tdata2=0x20),
            TriggerSlot(),
            TriggerSlot(),
        ),
        enables=(1, 1, 0, 0),
        bp_exp=0,
        vaddr=0x20,
    )
    await _apply_samples(
        env,
        [
            ("single DebugMode", single, 0x1),
            ("single DebugMode bpExp=1", single_bp_exp_enabled, 0x1),
            ("four-slot DebugMode", multi, 0x1),
            ("two-slot DebugMode", partial, 0x1),
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-ACTION-MULTI-SLOT")
async def test_template_action_multi_slot(env):
    """Multi-slot layered aggregation; undefined action codes yield 4'hF."""
    all_dmode = _txn(
        slots=tuple(_slot(action=1, tdata2=0x20) for _ in range(4)),
        enables=(1, 1, 1, 1),
        bp_exp=0,
        vaddr=0x20,
    )
    mixed = _txn(
        slots=(
            _slot(action=0, tdata2=0x20),
            _slot(action=1, tdata2=0x20),
            _slot(action=0, tdata2=0x20),
            TriggerSlot(),
        ),
        enables=(1, 1, 1, 0),
        bp_exp=0,
        vaddr=0x20,
    )
    bp_only_disabled = _txn(
        slots=(
            _slot(action=0, tdata2=0x20),
            _slot(action=0, tdata2=0x20),
            TriggerSlot(),
            TriggerSlot(),
        ),
        enables=(1, 1, 0, 0),
        bp_exp=0,
        vaddr=0x20,
    )
    suppressed = _txn(
        slots=(
            _slot(action=1, select=1, tdata2=0x20),
            _slot(action=1, chain=1, tdata2=0x20),
            TriggerSlot(),
            TriggerSlot(),
        ),
        enables=(1, 1, 0, 0),
        bp_exp=0,
        vaddr=0x20,
    )
    undefined = _txn(
        slots=(
            _slot(action=0x2, tdata2=0x20),
            _slot(action=0x3, tdata2=0x20),
            _slot(action=0xE, tdata2=0x20),
            TriggerSlot(),
        ),
        enables=(1, 1, 1, 0),
        bp_exp=0,
        vaddr=0x20,
    )
    await _apply_samples(
        env,
        [
            ("multi-slot all DebugMode", all_dmode, 0x1),
            ("mixed action 0/1 DebugMode wins", mixed, 0x1),
            ("multi-slot bpExp=0 disabled", bp_only_disabled, 0xF),
            ("chain/select suppressed slots", suppressed, 0xF),
            ("undefined action 2/3/E", undefined, 0xF),
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-ACTION-BP-PRECONDITION")
async def test_template_action_bp_precondition(env):
    """Non-firing action=4'h0 candidates with bpExp=1 produce 4'hF."""
    await _apply_samples(
        env,
        [
            (
                "bp candidate address miss",
                _scalar_txn(action=0, tdata2=0x20, vaddr=0x21, bp_exp=1),
                0xF,
            ),
            (
                "bp candidate select suppressed",
                _scalar_txn(action=0, select=1, tdata2=0x20, vaddr=0x20, bp_exp=1),
                0xF,
            ),
            (
                "bp candidate chain blocked",
                _scalar_txn(action=0, chain=1, tdata2=0x20, vaddr=0x20, bp_exp=1),
                0xF,
            ),
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-ACTION-NONE-UNSUPPORTED")
async def test_template_action_none_unsupported(env):
    """Undefined action codes (2..F except 8/9) enter neither branch -> 4'hF."""
    samples = []
    for action_code in (0x2, 0x3, 0x4, 0x7, 0xA, 0xE, 0xF):
        for bp_exp in (0, 1):
            samples.append(
                (
                    f"action=0x{action_code:X} bpExp={bp_exp}",
                    _scalar_txn(
                        action=action_code,
                        tdata2=0x20,
                        vaddr=0x20,
                        bp_exp=bp_exp,
                    ),
                    0xF,
                )
            )
    await _apply_samples(env, samples)
