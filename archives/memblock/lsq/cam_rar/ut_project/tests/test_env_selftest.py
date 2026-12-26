"""Environment selftests for the LqPAddrModule Bundle mapping and ownership.

These checks validate the binding layer itself: complete real-port coverage,
direction/width verification, missing/extra-field rejection, and single-owner
claim enforcement.  They are `selftest`/`envcheck` evidence only and do not
claim DUT functional correctness.
"""

from __future__ import annotations

import pytest

from env.bundle import (
    EXPECTED_PORT_NAMES,
    MASK_PREFIXES,
    NUM_SLOTS,
    PORT_SPECS,
    ROLE_EXECUTION_BACKEND,
    ROLE_MONITOR,
    ROLE_QUERY_DRIVER,
    ROLE_WRITE_DRIVER,
    LqPAddrBundle,
    OwnershipError,
    PortBindingError,
    PortOwnership,
    decode_mask,
    ports_for_role,
    validate_exported_ports,
)


class _ProxyXPort:
    def __init__(self, inner, *, extra=(), hidden=()):
        self._inner = inner
        self._extra = tuple(extra)
        self._hidden = set(hidden)

    def GetKeys(self):
        return [k for k in self._inner.GetKeys() if k not in self._hidden] + list(self._extra)


class _ProxyDut:
    def __init__(self, inner, *, hidden=(), overrides=None, extra_keys=()):
        self._inner = inner
        self._hidden = set(hidden)
        self._overrides = dict(overrides or {})
        self._extra_keys = tuple(extra_keys)

    def GetXPort(self):
        return _ProxyXPort(
            self._inner.GetXPort(), extra=self._extra_keys, hidden=self._hidden
        )

    def __getattr__(self, name):
        if name in self._hidden:
            raise AttributeError(name)
        if name in self._overrides:
            return self._overrides[name]
        return getattr(self._inner, name)


class _FakeSignal:
    def __init__(self, width, is_output):
        self._width = width
        self._is_output = is_output

    def W(self):
        return self._width if self._width > 1 else 0

    def IsOutIO(self):
        return self._is_output


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_binds_all_exported_ports(native_dut):
    bundle = LqPAddrBundle.bind_dut(native_dut)
    assert len(PORT_SPECS) == len(EXPECTED_PORT_NAMES) == 398
    assert set(bundle.keys()) == set(EXPECTED_PORT_NAMES)

    sample = bundle.sample().as_dict()
    assert set(sample) == set(EXPECTED_PORT_NAMES)
    assert all(isinstance(value, int) for value in sample.values())

    for spec in PORT_SPECS:
        signal = getattr(native_dut, spec.name)
        assert bool(signal.IsOutIO()) == spec.is_output, spec.name
        raw_width = int(signal.W())
        effective_width = 1 if raw_width <= 0 else raw_width
        assert effective_width == spec.width, spec.name

    # Cropped/absent ports must not be invented in the Bundle.
    for absent in (
        "reset",
        "io_releaseMmask_0_0",
        "io_releaseMmask_1_0",
        "io_releaseViolationMmask_3_0",
        "io_violationCheckLine",
        "io_ren_0",
        "io_raddr_0",
        "io_rdata_0",
    ):
        assert absent not in bundle

    # decode_mask reconstructs one bit per physical slot.
    for prefix_key, prefix in MASK_PREFIXES.items():
        mask = decode_mask(sample, prefix_key)
        assert 0 <= mask < (1 << NUM_SLOTS), prefix_key
        for slot in range(NUM_SLOTS):
            assert ((mask >> slot) & 1) == (int(sample[f"{prefix}{slot}"]) & 1)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_interface_mismatches(native_dut):
    validate_exported_ports(native_dut)

    missing = _ProxyDut(native_dut, hidden=("io_wdata_1",))
    with pytest.raises(PortBindingError, match="missing"):
        validate_exported_ports(missing)
    with pytest.raises(PortBindingError, match="missing"):
        LqPAddrBundle.bind_dut(missing)

    extra = _ProxyDut(native_dut, extra_keys=("reset",))
    with pytest.raises(PortBindingError, match="unexpected exported ports"):
        validate_exported_ports(extra)

    wrong_width = _ProxyDut(
        native_dut, overrides={"io_waddr_0": _FakeSignal(6, False)}
    )
    with pytest.raises(PortBindingError, match="width mismatch for 'io_waddr_0'"):
        validate_exported_ports(wrong_width)

    wrong_dir = _ProxyDut(
        native_dut, overrides={"io_releaseMmask_2_0": _FakeSignal(1, False)}
    )
    with pytest.raises(
        PortBindingError, match="direction mismatch for 'io_releaseMmask_2_0'"
    ):
        validate_exported_ports(wrong_dir)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_port_ownership_rejects_duplicate_claims():
    assert len(ports_for_role(ROLE_WRITE_DRIVER)) == 9
    assert len(ports_for_role(ROLE_QUERY_DRIVER)) == 4
    assert len(ports_for_role(ROLE_EXECUTION_BACKEND)) == 1
    assert len(ports_for_role(ROLE_MONITOR)) == 384

    writer_a = object()
    writer_b = object()
    query = object()
    backend = object()
    monitor = object()

    ownership = PortOwnership()
    claimed = ownership.claim_role(ROLE_WRITE_DRIVER, writer_a, label="write-driver-a")
    assert len(claimed) == 9
    # Same owner re-claiming the same role is idempotent.
    assert ownership.claim_role(ROLE_WRITE_DRIVER, writer_a) == claimed

    with pytest.raises(OwnershipError, match="claim conflict"):
        ownership.claim_role(ROLE_WRITE_DRIVER, writer_b, label="write-driver-b")
    with pytest.raises(OwnershipError, match="claim conflict"):
        ownership.claim_field("io_wen_0", writer_b, role=ROLE_WRITE_DRIVER)

    with pytest.raises(OwnershipError, match="unknown ownership role"):
        ownership.claim_role("not-a-role", writer_b)
    with pytest.raises(OwnershipError, match="role mismatch"):
        ownership.claim_field("io_releaseMmask_2_0", writer_a, role=ROLE_WRITE_DRIVER)

    ownership.claim_role(ROLE_QUERY_DRIVER, query)
    ownership.claim_role(ROLE_EXECUTION_BACKEND, backend)
    ownership.claim_role(ROLE_MONITOR, monitor)
    assert ownership.unclaimed() == ()
    ownership.ensure_complete()
    assert len(ownership.snapshot()) == 398

    ownership.release(writer_a)
    assert len(ownership.unclaimed()) == 9
    with pytest.raises(OwnershipError, match="have no owner"):
        ownership.ensure_complete()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_write_and_query_smoke(env):
    from transactions import QueryKeys, WriteCycle

    await env.set_query_keys(QueryKeys(viol0=0x1111, viol1=0x2222, viol2=0x3333, release2=0x1234))
    snap = await env.write_cycle(WriteCycle.single(0, 5, 0x1234))
    assert (snap.masks.release2 >> 5) & 1 == 1
    assert (snap.masks.viol0 >> 5) & 1 == 0

    snap = await env.write_cycle(
        WriteCycle.from_rows([(11, 0xAAAA), None, (48, 0x1234)])
    )
    assert (snap.masks.release2 >> 5) & 1 == 1
    assert (snap.masks.release2 >> 48) & 1 == 1

    await env.set_query_keys(QueryKeys(viol0=0x1234, viol1=0xAAAA, viol2=0x2222, release2=0x0000))
    snap = await env.idle_cycle()
    assert (snap.masks.viol0 >> 5) & 1 == 1
    assert (snap.masks.viol0 >> 48) & 1 == 1
    assert (snap.masks.viol1 >> 11) & 1 == 1

    report = await env.finish()
    assert report["accepted_writes"] == 3
    assert report["checker_failed"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_timing_pre_post_edge_samples(env):
    from transactions import QueryKeys, WriteCycle

    await env.set_query_keys(
        QueryKeys(viol0=0x1111, viol1=0x2222, viol2=0x3333, release2=0x4444)
    )
    first = await env.write_cycle(WriteCycle.single(0, 3, 0x1111))
    assert (first.masks.viol0 >> 3) & 1 == 1
    assert (first.masks.release2 >> 3) & 1 == 0

    # Keep keys stable across the edge: old key on viol0, new key on release2,
    # and distinct miss keys on viol1/viol2.
    await env.set_query_keys(
        QueryKeys(viol0=0x1111, viol1=0x4444, viol2=0x3333, release2=0x2222)
    )
    pre, post = await env.write_cycle_with_edge_samples(
        WriteCycle.single(2, 3, 0x2222)
    )
    # Pre-edge: old value still visible; new value must not appear early.
    assert (pre.masks.viol0 >> 3) & 1 == 1
    assert (pre.masks.release2 >> 3) & 1 == 0
    assert (pre.masks.viol1 >> 3) & 1 == 0
    # Post-edge: new value visible on its own key; old key no longer matches.
    assert (post.masks.viol0 >> 3) & 1 == 0
    assert (post.masks.release2 >> 3) & 1 == 1
    assert (post.masks.viol1 >> 3) & 1 == 0
    assert env.model.slot_value(3) == 0x2222

    report = await env.finish()
    assert report["accepted_writes"] == 2
    assert report["checker_failed"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_hold_poison_and_reuse_compare_chain(env):
    from transactions import QueryKeys, WriteCycle

    await env.set_query_keys(
        QueryKeys(viol0=0xAAAA, viol1=0xCCCC, viol2=0xDDDD, release2=0xAAAA)
    )
    await env.write_cycle(WriteCycle.single(0, 0, 0xAAAA))

    # Port 0 is disabled and poisoned with changing legal addr/data; port 1
    # writes slot 5. Only slot 5 may change.
    snap = await env.write_cycle(
        WriteCycle.from_rows([(0, 0, 0xBBBB), (5, 0xCCCC), None])
    )
    assert (snap.masks.release2 >> 0) & 1 == 1
    assert (snap.masks.viol1 >> 5) & 1 == 1
    assert (snap.masks.viol0 >> 5) & 1 == 0

    # Adjacent-cycle same-slot overwrite on port 2.
    snap = await env.write_cycle(WriteCycle.single(2, 0, 0xDDDD))
    assert (snap.masks.release2 >> 0) & 1 == 0
    assert (snap.masks.viol2 >> 0) & 1 == 1
    assert (snap.masks.viol1 >> 5) & 1 == 1

    snap = await env.idle_cycle()
    assert (snap.masks.viol2 >> 0) & 1 == 1
    assert (snap.masks.viol1 >> 5) & 1 == 1

    report = await env.finish()
    assert report["accepted_writes"] == 4
    assert report["checker_failed"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_checker_negative_controls(env):
    from toffee import ScoreboardMismatch
    from transactions import MaskSnapshot, QueryKeys, WriteCycle

    await env.set_query_keys(
        QueryKeys(viol0=0xBEEF, viol1=0x1111, viol2=0x2222, release2=0x3333)
    )
    snap = await env.write_cycle(WriteCycle.single(1, 7, 0xBEEF))
    assert (snap.masks.viol0 >> 7) & 1 == 1
    assert (snap.masks.release2 >> 7) & 1 == 0
    written_mask = env.model.written_bitmask()
    assert written_mask == (1 << 7)

    # Single error control 1: wrong expected port mask (oracle misses hit).
    wrong_expected = MaskSnapshot(
        viol0=snap.masks.viol0 & ~(1 << 7),
        viol1=snap.masks.viol1,
        viol2=snap.masks.viol2,
        release2=snap.masks.release2,
    )
    with pytest.raises(ScoreboardMismatch) as wrong_expected_error:
        env.checker.check(
            keys=snap.keys,
            expected=wrong_expected,
            actual=snap.masks,
            written_mask=written_mask,
            tag="neg-wrong-expected",
        )
    assert "viol0" in str(wrong_expected_error.value)

    # Single error control 2: spurious actual mask bit on a written slot.
    wrong_actual = MaskSnapshot(
        viol0=snap.masks.viol0,
        viol1=snap.masks.viol1,
        viol2=snap.masks.viol2,
        release2=snap.masks.release2 | (1 << 7),
    )
    with pytest.raises(ScoreboardMismatch) as wrong_actual_error:
        env.checker.check(
            keys=snap.keys,
            expected=env.model.expected_masks(snap.keys),
            actual=wrong_actual,
            written_mask=written_mask,
            tag="neg-wrong-actual",
        )
    assert "release2" in str(wrong_actual_error.value)

    # Single error control 3: oracle expected bit outside written slots must
    # fail before masking can hide it.
    bad_expected = MaskSnapshot(
        viol0=snap.masks.viol0 | (1 << 50),
        viol1=snap.masks.viol1,
        viol2=snap.masks.viol2,
        release2=snap.masks.release2,
    )
    with pytest.raises(AssertionError, match="outside written mask"):
        env.checker.check(
            keys=snap.keys,
            expected=bad_expected,
            actual=snap.masks,
            written_mask=written_mask,
            tag="neg-unwritten-bit",
        )

    report = await env.finish()
    assert report["checker_checked"] == 4
    assert report["checker_passed"] == 2
    assert report["checker_failed"] == 2


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_completion_and_duplicate_driver_controls(env):
    from toffee import ScoreboardMismatch  # noqa: F401
    from transactions import ProtocolError, QueryKeys, WriteCycle
    from env.driver import LqPAddrWriteDriver

    # Clean legal control first.
    await env.set_query_keys(QueryKeys.uniform(0x1357))
    await env.write_cycle(WriteCycle.single(0, 1, 0x1357))

    # Duplicate real driver claim on the same pins must fail at the claim
    # boundary, not silently create a second writer.
    second = LqPAddrWriteDriver(
        env.dut.clock,
        env.write_bits,
        idle=WriteCycle.idle().as_field_values(),
        name="second-write-driver",
    )
    with pytest.raises(Exception) as claimed:
        await second.__aenter__()
    assert "claim" in str(claimed.value).lower() or "already" in str(claimed.value).lower()
    second.close()

    # Staged but unaccepted write is an unresolved completion obligation.
    env.write_driver.stage(WriteCycle.single(0, 9, 0x2468))
    with pytest.raises(ProtocolError, match="staged but was never accepted"):
        await env.finish()
    env.write_driver.quiesce()

    report = await env.finish()
    assert report["accepted_writes"] == 1
    assert report["checker_failed"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transactions_reject_illegal_requests():
    from transactions import QueryKeys, WriteCycle, WritePortCommand

    with pytest.raises(ValueError, match="outside"):
        WritePortCommand(1, 96, 0)
    with pytest.raises(ValueError, match="outside"):
        WritePortCommand(1, 0, 0x10000)
    with pytest.raises(ValueError, match="distinct"):
        WriteCycle.from_rows([(2, 0x11), (2, 0x22), None])
    with pytest.raises(ValueError, match="port rows"):
        WriteCycle.from_rows([(2, 0x11), None])
    with pytest.raises(ValueError, match="outside"):
        QueryKeys.uniform(0x10000)
