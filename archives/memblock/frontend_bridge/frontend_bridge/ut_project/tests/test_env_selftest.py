"""Environment fixture positive and negative self-checks for FrontendBridge.

These tests are marked selftest + envcheck: they validate the environment
interaction/comparison/completion chain and do not grant DUT functional credit.
Single-error controls assert the failure is raised at the intended checkpoint
(not masked by a setup error).
"""

from types import MappingProxyType

import pytest
from toffee import ScoreboardMismatch

from env import (
    BundleContractError,
    CheckerError,
    ClaimConflictError,
    DuplicateClaimError,
    EXPECTED_PORTS,
    FrontendBridgeBundle,
    FrontendBridgeChecker,
    MissingPortError,
    OWNER_BY_PORT,
    PATH_LAYOUT,
    PinOwnership,
    PortDirectionError,
    PortSnapshot,
    PortWidthError,
    load_coverage_model,
    validate_dut_ports,
)
from transactions import (
    TransactionFieldError,
    coerce_a_request,
    coerce_d_response,
    expected_output_fields,
    minimal_a_request,
    minimal_d_response,
)


def _new_values():
    return {name: 0 for name in EXPECTED_PORTS}


def _port(path, channel, key):
    layout = PATH_LAYOUT[path][channel]
    if key in ("valid", "ready"):
        return layout[key][0]
    return layout["bits"][key][0]


def _set(values, path, channel, *, valid=None, ready=None, bits=None):
    layout = PATH_LAYOUT[path][channel]
    if valid is not None and "valid" in layout:
        values[_port(path, channel, "valid")] = int(valid)
    if ready is not None and "ready" in layout:
        values[_port(path, channel, "ready")] = int(ready)
    if bits:
        for name, value in bits.items():
            values[_port(path, channel, name)] = int(value)


def _snap(values, tick):
    return PortSnapshot(
        tick=tick,
        phase=None,
        values=MappingProxyType(dict(values)),
        x_masks=MappingProxyType({name: 0 for name in EXPECTED_PORTS}),
    )


def _make_checker():
    cov = load_coverage_model()
    groups = {
        name.split(".")[-1]: group
        for name, group in cov.instantiate_formal_groups()
    }
    return FrontendBridgeChecker(groups, cov, PATH_LAYOUT), cov


class _FakeSignal:
    def __init__(self, is_in, width):
        self._is_in = is_in
        self._width = 0 if width == 1 else width

    def IsInIO(self):
        return self._is_in

    def IsOutIO(self):
        return not self._is_in

    def W(self):
        return self._width


class _FakePort:
    def __init__(self, pins):
        self._pins = pins

    def GetKeys(self):
        return list(self._pins)

    def __getitem__(self, key):
        return self._pins[key]


class _FakeDut:
    def __init__(self, pins):
        self._port = _FakePort(pins)

    def GetXPort(self):
        return self._port


def _fake_pins():
    return {
        name: _FakeSignal(spec.direction == "in", spec.width)
        for name, spec in EXPECTED_PORTS.items()
    }


# ---------------------------------------------------------------------------
# Bundle contract and ownership controls
# ---------------------------------------------------------------------------
@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_contract_negative_controls():
    base = _fake_pins()
    assert validate_dut_ports(_FakeDut(dict(base))) is not None

    missing = dict(base)
    missing.pop("auto_icache_in_a_valid")
    with pytest.raises(MissingPortError) as exc:
        validate_dut_ports(_FakeDut(missing))
    assert "auto_icache_in_a_valid" in str(exc.value)

    extra = dict(base)
    extra["auto_unknown_port"] = _FakeSignal(True, 1)
    with pytest.raises(BundleContractError) as exc:
        validate_dut_ports(_FakeDut(extra))
    assert "auto_unknown_port" in str(exc.value)

    wrong_dir = dict(base)
    wrong_dir["auto_icache_in_a_valid"] = _FakeSignal(False, 1)
    with pytest.raises(PortDirectionError):
        validate_dut_ports(_FakeDut(wrong_dir))

    wrong_width = dict(base)
    wrong_width["auto_icache_in_a_bits_source"] = _FakeSignal(True, 3)
    with pytest.raises(PortWidthError):
        validate_dut_ports(_FakeDut(wrong_width))

    ownership = PinOwnership()
    owner = OWNER_BY_PORT["auto_icache_in_a_valid"]
    ownership.claim_driver(owner, ["auto_icache_in_a_valid"])
    with pytest.raises(DuplicateClaimError):
        ownership.claim_driver(owner, ["auto_icache_in_a_valid"])
    with pytest.raises(ClaimConflictError):
        ownership.claim_driver(
            "downstream.a.icache", ["auto_icache_in_a_bits_source"]
        )
    with pytest.raises(PortDirectionError):
        ownership.claim_driver(owner, ["auto_icache_in_a_ready"])
    with pytest.raises(MissingPortError):
        ownership.claim_driver(owner, ["auto_not_a_port"])
    ownership.assert_all_owned()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_field_controls():
    with pytest.raises(TransactionFieldError):
        coerce_a_request("icache", {"source": 1, "address": 2})  # missing user_alias
    with pytest.raises(TransactionFieldError):
        coerce_a_request("icache", {"source": 1, "address": 2, "user_alias": 0, "extra": 0})
    with pytest.raises(TransactionFieldError):
        coerce_a_request("icache", {"source": 1, "address": 1 << 48, "user_alias": 0})
    with pytest.raises(TransactionFieldError):
        coerce_d_response("no_such_path", {})
    expected = expected_output_fields(
        "icache", "out_a", {"source": 3, "address": 0x1234, "user_alias": 2}
    )
    assert expected["opcode"] == 4
    assert expected["size"] == 6
    assert expected["user_reqSource"] == 1
    assert expected["corrupt"] == 0


# ---------------------------------------------------------------------------
# Checker positive and single-error controls
# ---------------------------------------------------------------------------
@pytest.mark.selftest
@pytest.mark.envcheck
def test_minimal_legal_transaction_controls():
    for path in ("icache", "icachectrl", "instr_uncache"):
        req = minimal_a_request(path)
        assert req.bits_values() == {name: 0 for name in req.FIELDS}
        resp = minimal_d_response(path)
        assert resp.bits_values() == {name: 0 for name in resp.FIELDS}
    req = minimal_a_request("icache")
    changed = req.with_changes(source=5, address=0x1234, user_alias=1)
    assert (changed.source, changed.address, changed.user_alias) == (5, 0x1234, 1)
    assert req.bits_values()["source"] == 0
    with pytest.raises(TransactionFieldError):
        req.with_changes(unknown=1)
    with pytest.raises(TransactionFieldError):
        req.with_changes(address=1 << 48)
    with pytest.raises(TransactionFieldError):
        coerce_a_request("icache", minimal_d_response("icache"))
    with pytest.raises(TransactionFieldError):
        minimal_a_request("no_such_path")
    with pytest.raises(TransactionFieldError):
        minimal_d_response("no_such_path")


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_legal_accept_deliver_control():
    checker, _cov = _make_checker()
    values = _new_values()
    _set(values, "icache", "in_a", valid=1, ready=1,
         bits={"source": 3, "address": 0x1234, "user_alias": 2})
    checker.process(_snap(values, 1))
    assert checker.outstanding()["icache"]["a"] == 1

    expected = expected_output_fields(
        "icache", "out_a", {"source": 3, "address": 0x1234, "user_alias": 2}
    )
    values2 = _new_values()
    _set(values2, "icache", "out_a", valid=1, ready=1, bits=expected)
    checker.process(_snap(values2, 3))
    assert checker.is_empty()
    assert checker.checked_comparisons == 1
    status = checker.scoreboard_status()["icache.out_a"]["check"]
    assert status.checked == 1 and status.passed == 1 and status.failed == 0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_wrong_field_control():
    checker, _cov = _make_checker()
    values = _new_values()
    _set(values, "icache", "in_a", valid=1, ready=1,
         bits={"source": 3, "address": 0x1234, "user_alias": 2})
    checker.process(_snap(values, 1))
    expected = expected_output_fields(
        "icache", "out_a", {"source": 3, "address": 0x1234, "user_alias": 2}
    )
    expected["address"] = 0x9999
    values2 = _new_values()
    _set(values2, "icache", "out_a", valid=1, ready=1, bits=expected)
    with pytest.raises(ScoreboardMismatch) as exc:
        checker.process(_snap(values2, 3))
    text = str(exc.value)
    assert "frontendbridge.icache.out_a" in text
    assert "address" in text


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_wrong_order_control():
    checker, _cov = _make_checker()
    first = {"source": 1, "address": 0x100, "user_alias": 0}
    second = {"source": 2, "address": 0x200, "user_alias": 1}
    values = _new_values()
    _set(values, "icache", "in_a", valid=1, ready=1, bits=first)
    checker.process(_snap(values, 1))
    values = _new_values()
    _set(values, "icache", "in_a", valid=1, ready=1, bits=second)
    checker.process(_snap(values, 3))
    # Deliver the second request first: identity/order mismatch at delivery.
    wrong = expected_output_fields("icache", "out_a", second)
    values = _new_values()
    _set(values, "icache", "out_a", valid=1, ready=1, bits=wrong)
    with pytest.raises(ScoreboardMismatch) as exc:
        checker.process(_snap(values, 5))
    assert "frontendbridge.icache.out_a" in str(exc.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_duplicate_response_control():
    checker, _cov = _make_checker()
    req = {"source": 3, "address": 0x1234, "user_alias": 2}
    values = _new_values()
    _set(values, "icache", "in_a", valid=1, ready=1, bits=req)
    checker.process(_snap(values, 1))
    expected = expected_output_fields("icache", "out_a", req)
    values = _new_values()
    _set(values, "icache", "out_a", valid=1, ready=1, bits=expected)
    checker.process(_snap(values, 3))
    assert checker.is_empty()
    # Same response appears a second time with an empty ledger.
    with pytest.raises(CheckerError) as exc:
        checker.process(_snap(values, 5))
    assert "empty independent ledger" in str(exc.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_zero_accept_control():
    checker, _cov = _make_checker()
    values = _new_values()
    _set(values, "icache", "in_a", valid=1, ready=0,
         bits={"source": 3, "address": 0x1234, "user_alias": 2})
    checker.process(_snap(values, 1))
    assert checker.outstanding()["icache"]["a"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_backpressure_stability_controls():
    req = {"source": 3, "address": 0x1234, "user_alias": 2}
    expected = expected_output_fields("icache", "out_a", req)

    # Legal control: hold for two cycles then recover and deliver.
    checker, _cov = _make_checker()
    values = _new_values()
    _set(values, "icache", "in_a", valid=1, ready=1, bits=req)
    checker.process(_snap(values, 1))
    hold = _new_values()
    _set(hold, "icache", "out_a", valid=1, ready=0, bits=expected)
    checker.process(_snap(hold, 3))
    checker.process(_snap(hold, 5))
    recover = _new_values()
    _set(recover, "icache", "out_a", valid=1, ready=1, bits=expected)
    checker.process(_snap(recover, 7))
    assert checker.is_empty()
    assert checker.hold_checks >= 2

    # Single error: payload changes while out_valid=1 and out_ready=0.
    checker, _cov = _make_checker()
    values = _new_values()
    _set(values, "icache", "in_a", valid=1, ready=1, bits=req)
    checker.process(_snap(values, 1))
    checker.process(_snap(hold, 3))
    changed = dict(expected)
    changed["address"] = 0x9999
    bad_hold = _new_values()
    _set(bad_hold, "icache", "out_a", valid=1, ready=0, bits=changed)
    with pytest.raises(ScoreboardMismatch) as exc:
        checker.process(_snap(bad_hold, 5))
    assert "stability" in str(exc.value)

    # Single error: valid drops while backpressured.
    checker, _cov = _make_checker()
    values = _new_values()
    _set(values, "icache", "in_a", valid=1, ready=1, bits=req)
    checker.process(_snap(values, 1))
    checker.process(_snap(hold, 3))
    dropped = _new_values()
    _set(dropped, "icache", "out_a", valid=0, ready=0, bits=expected)
    with pytest.raises(CheckerError) as exc:
        checker.process(_snap(dropped, 5))
    assert "dropped during backpressure" in str(exc.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_d_no_ready_controls():
    checker, _cov = _make_checker()
    response = {
        "opcode": 1, "param": 2, "size": 3, "source": 4, "sink": 5,
        "denied": 1, "data": 0xABC, "corrupt": 0,
    }
    values = _new_values()
    _set(values, "icache", "out_d", valid=1, ready=1, bits=response)
    checker.process(_snap(values, 1))
    assert checker.outstanding()["icache"]["d"] == 1
    expected = expected_output_fields("icache", "in_d", response)
    output = _new_values()
    _set(output, "icache", "in_d", valid=1, bits=expected)
    checker.process(_snap(output, 3))
    assert checker.is_empty()
    # A second in_d_valid cycle with an empty ledger is an unexpected output.
    with pytest.raises(CheckerError) as exc:
        checker.process(_snap(output, 5))
    assert "empty independent ledger" in str(exc.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_aux_coverage_local_sampling_control():
    cov = load_coverage_model()
    aux = dict(cov.instantiate_auxiliary_groups())
    group = aux["frontendbridge.aux_selftest"]
    cov.sample_aux_selftest(group, cov.PATH_ICACHE, cov.A_EVENT_ACCEPT)
    cov.sample_aux_selftest(group, cov.PATH_ICACHECTRL, cov.A_EVENT_DELIVER)
    report = group.report()
    points = {point["name"]: point for point in report["points"]}
    assert report["samples"] >= 2
    assert points["aux_path"]["counts"]["icache"] >= 1
    assert points["aux_path"]["counts"]["icachectrl"] >= 1
    assert points["aux_event"]["counts"]["accept"] >= 1
    assert points["aux_event"]["counts"]["deliver"] >= 1


# ---------------------------------------------------------------------------
# Real DUT environment fixture controls
# ---------------------------------------------------------------------------
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_legal_transaction_controls(env):
    await env.reset()
    await env.send_a("icache", {"source": 3, "address": 0x1234, "user_alias": 2})
    rec = await env.receive_a("icache", timeout_cycles=20)
    assert rec.address == 0x1234
    assert rec.fields["opcode"] == 4
    assert rec.fields["size"] == 6

    await env.send_a("icachectrl", {
        "opcode": 2, "param": 1, "size": 3, "source": 9,
        "address": 0x1234567, "mask": 0x5A, "data": 0xDEAD, "corrupt": 1,
    })
    rec = await env.receive_a("icachectrl", timeout_cycles=20)
    assert rec.opcode == 2
    assert "param" not in rec.fields  # unexported OBS gap, not invented

    await env.send_d("icache", {
        "opcode": 1, "param": 2, "size": 4, "source": 5, "sink": 7,
        "denied": 1, "data": 0x123456789ABCDEF, "corrupt": 1,
    })
    rec = await env.receive_d("icache", timeout_cycles=20)
    assert rec.source == 5
    assert rec.data == 0x123456789ABCDEF

    env.set_in_d_ready("icachectrl", 0)
    await env.send_d("icachectrl", {"opcode": 3, "size": 1, "source": 4, "data": 0x99})
    await env.advance(2)
    env.set_in_d_ready("icachectrl", 1)
    rec = await env.receive_d("icachectrl", timeout_cycles=20)
    assert rec.param == 0 and rec.sink == 0 and rec.denied == 0 and rec.corrupt == 0
    await env.finish(timeout_cycles=20, observe_cycles=2)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_backpressure_recovery_control(env):
    await env.reset()
    await env.send_a("icache", {"source": 1, "address": 0x100, "user_alias": 1})
    await env.send_a("icache", {"source": 2, "address": 0x200, "user_alias": 0})
    await env.backpressure("icache", cycles=2, channel="out_a")
    first = await env.receive_a("icache", timeout_cycles=20)
    second = await env.receive_a("icache", timeout_cycles=20)
    assert (first.source, first.address) == (1, 0x100)
    assert (second.source, second.address) == (2, 0x200)
    assert env.checker.hold_checks >= 1
    await env.finish(timeout_cycles=20, observe_cycles=2)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_submit_offer_vs_accept_control(env):
    await env.reset()
    env.set_out_a_ready("icache", 0)
    base = minimal_a_request("icache")
    for uid in range(4):
        await env.send_a(
            "icache", base.with_changes(source=uid, address=0x1000 + uid)
        )
    assert env.outstanding()["icache"]["a"] == 4
    with pytest.raises(ValueError):
        env.set_out_a_ready("icache", 2)
    pending = env.submit_a(
        "icache", base.with_changes(source=0xF, address=0x2000)
    )
    await env.advance(2)
    assert not pending.accepted
    assert not pending.done
    assert env.outstanding()["icache"]["a"] == 4
    env.set_out_a_ready("icache", 1)
    await pending.wait()
    assert pending.accepted
    got = []
    for _ in range(5):
        rec = await env.receive_a("icache", timeout_cycles=20)
        got.append(rec.source)
    assert got == [0, 1, 2, 3, 0xF]
    await env.finish(timeout_cycles=40, observe_cycles=2)

    pending_d = env.submit_d(
        "icachectrl",
        minimal_d_response("icachectrl").with_changes(opcode=2, data=0x55),
    )
    assert not pending_d.done
    await pending_d.wait()
    assert pending_d.accepted
    rec = await env.receive_d("icachectrl", timeout_cycles=20)
    assert (rec.opcode, rec.data) == (2, 0x55)
    await env.finish(timeout_cycles=20, observe_cycles=2)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_finish_rejects_outstanding_control(env):
    await env.reset()
    env.set_out_a_ready("icache", 0)
    await env.send_a("icache", {"source": 1, "address": 0x100, "user_alias": 0})
    assert env.outstanding()["icache"]["a"] == 1
    with pytest.raises(CheckerError) as exc:
        await env.finish(timeout_cycles=2, observe_cycles=0)
    assert "outstanding" in str(exc.value).lower()
    # Release the legal consumer and drain the accepted item; no auto-reset.
    env.set_out_a_ready("icache", 1)
    rec = await env.receive_a("icache", timeout_cycles=20)
    assert rec.address == 0x100
    await env.finish(timeout_cycles=20, observe_cycles=2)
