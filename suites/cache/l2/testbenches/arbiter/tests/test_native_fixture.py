import os
"""Check native construction, registration and cleanup without advancing the DUT."""

import gc
from weakref import ref

import pytest

from suites.cache.l2.dut.arbiter import DUTArbiterDut as DUTarbiter
from suites.cache.l2.testbenches.arbiter.env import open_native_dut


pytestmark = pytest.mark.selftest


@pytest.fixture
def finished_native_dut():
    # Keep the finished wrapper out of Toffee's fixture-value discovery.
    with open_native_dut(1) as dut:
        pending = [dut]

    def take_finished_dut():
        return pending.pop()

    return take_finished_dut


@pytest.fixture
def observe_native_lifecycle(monkeypatch):
    lifecycles = {}
    foreign_finishes = []
    construct = DUTarbiter.__init__
    finish = DUTarbiter.Finish

    def observe_construct(dut, argv, **paths):
        construct(dut, argv, **paths)
        lifecycles.setdefault(dut, []).append(("construct", tuple(argv)))

    def observe_finish(dut):
        finish(dut)
        events = lifecycles.get(dut)
        if events is None:
            foreign_finishes.append(id(dut))
        else:
            events.append(("finish",))

    monkeypatch.setattr(DUTarbiter, "__init__", observe_construct)
    monkeypatch.setattr(DUTarbiter, "Finish", observe_finish)
    yield lifecycles, foreign_finishes
    # Keep the observed wrappers alive through this check so their destructors
    # cannot satisfy the explicit owner cleanup obligation.
    for events in lifecycles.values():
        assert [event[0] for event in events] == ["construct", "finish"]


def test_native_fixture_registers_instance(observe_native_lifecycle, arbiter_native_dut, pytestconfig):
    lifecycles, _ = observe_native_lifecycle
    seed = int(os.environ.get("UCV_SEED", "1"))
    seed = 1 if seed is None else seed
    assert type(arbiter_native_dut) is DUTarbiter
    assert lifecycles == {arbiter_native_dut: [("construct", ("arbiter", f"+verilator+seed+{seed}"))]}


def test_native_owner_finishes_on_exception(observe_native_lifecycle, toffee_register_dut):
    class SetupError(Exception):
        pass

    lifecycles, _ = observe_native_lifecycle
    with pytest.raises(SetupError, match="fixture setup control"), open_native_dut(1) as dut:
        toffee_register_dut(dut)
        raise SetupError("fixture setup control")

    assert lifecycles == {dut: [("construct", ("arbiter", "+verilator+seed+1")), ("finish",)]}


def test_native_lifecycle_ignores_foreign_finalizer(
    finished_native_dut, observe_native_lifecycle, toffee_register_dut
):
    lifecycles, foreign_finishes = observe_native_lifecycle
    foreign_dut = finished_native_dut()
    foreign_id = id(foreign_dut)
    foreign_ref = ref(foreign_dut)

    assert foreign_id not in foreign_finishes
    del foreign_dut
    gc.collect()
    assert foreign_ref() is None
    assert foreign_finishes.count(foreign_id) == 1
    assert lifecycles == {}

    expected_construct = ("construct", ("arbiter", "+verilator+seed+1"))
    with open_native_dut(1) as dut:
        toffee_register_dut(dut)
        assert lifecycles == {dut: [expected_construct]}

    assert lifecycles == {dut: [expected_construct, ("finish",)]}
