"""Environment facility self-checks for LqMaskModule.

These tests verify the interaction and comparison chain itself (bundle binding
and ownership, single-driver claim conflicts, phase snapshots, checker
matching and legal-domain rejection).  They are infrastructure self-checks,
not DUT functional scenarios, and carry both ``selftest`` and ``envcheck``
markers.
"""

from collections import Counter

import pytest
from toffee import Bundle, Execution, Field, SignalDriver, ScoreboardMismatch, XCommClockBackend

from checker import ExpectedQuery
from env.bundle import (
    BundleOwnershipError,
    LqMaskPortBundle,
    OWNERSHIP,
    PORT_SPECS,
    PortBindingError,
    validate_port_surface,
)
from env.driver import LqMaskDriver
from transactions import (
    CycleInput,
    PortWrite,
    SLOT_MASK,
    TransactionError,
)


class _FakeSignal:
    def __init__(self, width: int, is_output: bool) -> None:
        self._width = width
        self._is_output = is_output

    def W(self) -> int:
        return self._width

    def IsOutIO(self) -> bool:
        return self._is_output


class _FakeXPort:
    def __init__(self, keys) -> None:
        self._keys = tuple(keys)

    def GetKeys(self):
        return self._keys


class _PortSurfaceProxy:
    """Delegate to the real DUT while perturbing only the validation surface."""

    def __init__(self, dut, *, drop=None, add=None, overrides=None) -> None:
        self._dut = dut
        self._drop = drop
        self._add = add
        self._overrides = dict(overrides or {})

    def GetXPort(self):
        keys = list(self._dut.GetXPort().GetKeys())
        if self._drop is not None:
            keys.remove(self._drop)
        if self._add is not None:
            keys.append(self._add)
        return _FakeXPort(keys)

    def __getattr__(self, name):
        if name in self._overrides:
            return self._overrides[name]
        return getattr(self._dut, name)


class _OutputDriver(SignalDriver):
    """Minimal concrete driver used to verify output-direction rejection."""

    def __init__(self, output_signal) -> None:
        super().__init__([output_signal], name="bad_output_driver")

    async def send(self, request):
        return None


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_bundle_and_step_positive(env):
    ports = env.ports
    assert len(PORT_SPECS) == 124
    assert len(OWNERSHIP) == 124
    counts = Counter(OWNERSHIP.values())
    assert counts == {"backend": 1, "driver": 11, "monitor": 112}
    validate_port_surface(env.dut)
    ports.check_ownership(dict(OWNERSHIP))
    assert len(ports.input_signals()) == 11
    assert len(ports.output_signals()) == 112
    sample = ports.sample()
    assert list(sample.keys()) == ["clock", "write", "query", "result"]
    assert len(sample["write"]["wen"]) == 3
    assert len(sample["write"]["waddr"]) == 3
    assert len(sample["write"]["wdata"]) == 3
    assert len(sample["query"]["data"]) == 2
    assert len(sample["result"]["mmask"]) == 2
    assert len(sample["result"]["mmask"][0]) == 56
    assert len(sample["result"]["mmask"][1]) == 56

    await env.flush_pipeline(3)
    observation = await env.step(CycleInput.idle(query_masks=(0, 0)))
    assert observation.pre.phase == "comb_stable"
    assert observation.post.phase == "rising_stable"
    assert observation.pre.cycle == observation.cycle == 3
    assert observation.post.cycle == 3
    env.check_inputs(observation.request, observation.pre)
    env.check_inputs(observation.request, observation.post)
    assert all(0 <= mask <= SLOT_MASK for mask in observation.pre.result_masks)
    assert all(0 <= mask <= SLOT_MASK for mask in observation.post.result_masks)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_bundle_missing_width_direction_and_ownership_controls(native_dut):
    ports = LqMaskPortBundle(native_dut)

    missing_proxy = _PortSurfaceProxy(native_dut, drop="io_waddr_0")
    with pytest.raises(PortBindingError, match="missing exported ports.*io_waddr_0"):
        validate_port_surface(missing_proxy)

    extra_proxy = _PortSurfaceProxy(native_dut, add="io_extra_port")
    with pytest.raises(PortBindingError, match="unexpected exported ports.*io_extra_port"):
        validate_port_surface(extra_proxy)

    width_proxy = _PortSurfaceProxy(
        native_dut, overrides={"io_waddr_0": _FakeSignal(5, False)}
    )
    with pytest.raises(PortBindingError, match="io_waddr_0 width mismatch: expected=6, actual=5"):
        validate_port_surface(width_proxy)

    dir_out_proxy = _PortSurfaceProxy(
        native_dut, overrides={"io_violationMmask_0_55": _FakeSignal(1, False)}
    )
    with pytest.raises(
        PortBindingError,
        match="io_violationMmask_0_55 direction mismatch: expected=output, actual=input",
    ):
        validate_port_surface(dir_out_proxy)

    dir_in_proxy = _PortSurfaceProxy(
        native_dut, overrides={"io_wen_0": _FakeSignal(1, True)}
    )
    with pytest.raises(
        PortBindingError, match="io_wen_0 direction mismatch: expected=input, actual=output"
    ):
        validate_port_surface(dir_in_proxy)

    # Bundle.bind itself rejects missing source and width mismatch; no zero fill.
    with pytest.raises(AttributeError):
        Bundle.bind(native_dut, {"missing": Field("io_missing_port", 1)})
    with pytest.raises(ValueError, match="width mismatch"):
        Bundle.bind(native_dut, {"clock": Field("clock", 2)})

    valid = dict(OWNERSHIP)
    conflict = dict(valid)
    conflict["clock"] = "driver"
    with pytest.raises(BundleOwnershipError, match="ownership conflict"):
        ports.check_ownership(conflict)
    missing_claim = dict(valid)
    missing_claim.pop("io_wen_0")
    with pytest.raises(BundleOwnershipError, match="miss exported ports"):
        ports.check_ownership(missing_claim)
    unknown_claim = dict(valid)
    unknown_claim["io_extra_port"] = "monitor"
    with pytest.raises(BundleOwnershipError, match="unknown ports"):
        ports.check_ownership(unknown_claim)
    empty_claim = dict(valid)
    empty_claim["clock"] = " "
    with pytest.raises(BundleOwnershipError, match="empty owner claim"):
        ports.check_ownership(empty_claim)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_driver_claim_conflict_control(native_dut):
    ports = LqMaskPortBundle(native_dut)
    driver_a = LqMaskDriver(ports.clock, ports)
    driver_b = LqMaskDriver(ports.clock, ports)
    backend = XCommClockBackend(native_dut.GetXClock())
    try:
        with pytest.raises(RuntimeError, match="signals already have a driver"):
            async with Execution(backend, drivers=[driver_a, driver_b]):
                pass
    finally:
        close = getattr(backend, "close", None)
        if callable(close):
            close()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_driver_output_direction_control(native_dut):
    backend = XCommClockBackend(native_dut.GetXClock())
    driver = _OutputDriver(native_dut.io_violationMmask_0_0)
    try:
        with pytest.raises(ValueError, match="cannot drive DUT outputs"):
            async with Execution(backend, drivers=[driver]):
                pass
    finally:
        close = getattr(backend, "close", None)
        if callable(close):
            close()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_timing_sampling_and_checker_positive(env):
    await env.flush_pipeline(3)
    known = 1 << 5

    # Establish known slot 5 value 0x0001.
    persist = await env.step(
        CycleInput.single_write(5, 0x0001, query_masks=(0, 0))
    )
    env.check_inputs(persist.request, persist.pre)
    env.check_inputs(persist.request, persist.post)

    # Let the write become visible (N+1) and settle with query masks (1, 2).
    await env.step(CycleInput.idle(query_masks=(1, 2)))
    old_obs = await env.step(CycleInput.idle(query_masks=(1, 2)))
    env.check_inputs(old_obs.request, old_obs.pre)
    env.check_query(ExpectedQuery((known, 0), known), old_obs.pre)
    env.check_query(ExpectedQuery((known, 0), known), old_obs.post)

    # Rewrite slot 5 with 0x0002 at rising edge N; query masks (1,2) identify OLD/NEW.
    n_obs = await env.step(
        CycleInput.single_write(5, 0x0002, query_masks=(1, 2))
    )
    env.check_inputs(n_obs.request, n_obs.pre)
    env.check_inputs(n_obs.request, n_obs.post)
    env.check_query(ExpectedQuery((known, 0), known), n_obs.pre)
    env.check_query(ExpectedQuery((known, 0), known), n_obs.post)

    # Edge N+1: pre still old, post shows new key on query port 0.
    n1_obs = await env.step(CycleInput.idle(query_masks=(1, 2)))
    env.check_inputs(n1_obs.request, n1_obs.pre)
    env.check_query(ExpectedQuery((known, 0), known), n1_obs.pre)
    env.check_query(ExpectedQuery((0, known), known), n1_obs.post)

    # Combinational query change without clock does not advance cycle counter.
    before_cycle = env.cycle
    comb_snapshot = await env.query_without_clock(0x0002, 0x0001)
    assert env.cycle == before_cycle
    assert comb_snapshot.phase == "comb_stable"
    env.check_query(ExpectedQuery((known, 0), known), comb_snapshot)

    # Reconstruct slot 5's 16-bit value through 16 single-bit combinational queries.
    value = 0
    for bit in range(16):
        snapshot = await env.query_without_clock(1 << bit, 0)
        expected_hit = known if ((0x0002 >> bit) & 1) else 0
        env.check_query(ExpectedQuery((expected_hit, 0), known), snapshot)
        if snapshot.hit(0, 5):
            value |= 1 << bit
    assert value == 0x0002

    # Return to a normal step after combinational-only queries.
    final_obs = await env.step(CycleInput.idle(query_masks=(0, 0)))
    env.check_inputs(final_obs.request, final_obs.pre)
    assert final_obs.cycle == before_cycle
    assert env.cycle == before_cycle + 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_checker_and_input_negative_controls(env):
    await env.flush_pipeline(3)
    known = 1 << 7
    await env.step(CycleInput.single_write(7, 0x0080, query_masks=(0x0080, 0)))
    await env.step(CycleInput.idle(query_masks=(0x0080, 0)))
    observation = await env.step(CycleInput.idle(query_masks=(0x0080, 0)))
    env.check_query(ExpectedQuery((known, 0), known), observation.post)

    # Single-error control: wrong expected vector must be rejected at check.
    with pytest.raises(ScoreboardMismatch) as mismatch:
        env.check_query(ExpectedQuery((0, known), known), observation.post)
    assert "mismatch" in str(mismatch.value).lower()

    # Single-error control: wrong input transaction must be rejected at check.
    with pytest.raises(ScoreboardMismatch):
        env.check_inputs(CycleInput.idle(query_masks=(0, 0)), observation.post)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_transaction_legal_domain_controls():
    with pytest.raises(TransactionError, match="same-cycle same-address"):
        CycleInput.parallel_writes(
            [PortWrite.write(3, 1), PortWrite.write(3, 2), PortWrite.disabled()]
        )
    with pytest.raises(TransactionError, match="enabled write slot"):
        PortWrite.write(56, 1)
    with pytest.raises(TransactionError, match="disabled write slot"):
        PortWrite.disabled(64, 1)
    with pytest.raises(TransactionError, match="query mask"):
        CycleInput.idle(query_masks=(0x10000, 0))
    with pytest.raises(TransactionError, match="requires 3 explicit entries"):
        CycleInput.parallel_writes([PortWrite.disabled()])
    with pytest.raises(TransactionError, match="writes must be a tuple"):
        CycleInput(writes=(PortWrite.disabled(),), query_masks=(0, 0))
    with pytest.raises(TransactionError, match="requires enabled, slot and data fields"):
        CycleInput(
            writes=({"enabled": True, "slot": 1}, PortWrite.disabled(), PortWrite.disabled()),
            query_masks=(0, 0),
        )
    # Legal positive control: disabled port poison at width boundary is allowed.
    legal = CycleInput.single_write(0, 0xFFFF, disabled_poison=(63, 0xFFFF))
    assert legal.writes[0] == PortWrite.write(0, 0xFFFF)
    assert legal.writes[1] == PortWrite.disabled(63, 0xFFFF)
