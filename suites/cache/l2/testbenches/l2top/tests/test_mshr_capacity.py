"""Reserve the last MSHR slot for a lawful SnpUnique while demand is outstanding."""

import pytest

from suites.cache.l2.testbenches.l2top.checker import check_mshr_capacity_state, check_mshr_capacity_traffic
from suites.cache.l2.testbenches.l2top.env import replay_public_inputs
from suites.cache.l2.testbenches.l2top.env.chi_coherence import MshrCapacityMonitor
from .test_chi_coherence_replay import bound_outer_projection
from .test_chi_nested_cmo import FULL_LINK_BALANCES


@pytest.mark.parametrize(("count", "vector_sha", "fst_sha"), [
    pytest.param(14, "110e5cffa4d516e69b28bfea67d7e797c08d080a213a6cc3b0b9888c719bd04a",
                 "9f9c82d297cb83e640f36a16d05ea74238947491c8973abe3fd086ae005b5a37", id="14"),
    pytest.param(15, "dfb87e2836a1fe347139546e3b907d48d7e74231aeac289a8debf9d991af98ab",
                 "c0986cd80524cee6d2a0e6e0e996991ae60c1af889391de4cf064f582c4ff055", id="15"),
])
def test_mshr_capacity(l2top_reset_asserted_before_first_eval, record_property, count, vector_sha, fst_sha):
    changes = bound_outer_projection(
        "mshr-capacity-20261222", str(count), vector_sha, fst_sha, 1552, record_property,
    )
    dut = l2top_reset_asserted_before_first_eval
    monitor = MshrCapacityMonitor(dut)
    replay_public_inputs(dut, changes, 1552, monitor.sample)
    monitor.finish()
    assert monitor.credits == FULL_LINK_BALANCES, ("MSHR six-link settlement", monitor.credits)
    check_mshr_capacity_traffic(monitor, count)
    check_mshr_capacity_state(monitor.history, count)

    # Distinguish a missing in-flight A reservation, premature B unblock
    # and an incorrect slot identity without changing the offered stimulus.
    for edge, index in ((1156, 0), (1205, 1)):
        mutated = dict(monitor.history)
        *fields, gates = mutated[edge]
        gates = tuple(value ^ int(position == index) for position, value in enumerate(gates))
        mutated[edge] = (*fields, gates)
        with pytest.raises(AssertionError, match="MSHR A/B capacity"):
            check_mshr_capacity_state(mutated, count)
    corrupted = dict(monitor.history)
    admissions, slots, alloc, pipes, block = corrupted[1187]
    slots = dict(slots)
    original = slots[count]
    slots[count] = (original[0], original[1] ^ 1, *original[2:])
    corrupted[1187] = (admissions, slots, alloc, pipes, block)
    with pytest.raises(AssertionError, match="MSHR live identity/retirement"):
        check_mshr_capacity_state(corrupted, count)
    print(f"{count} simultaneous A generations, reserved B uses slot {count}; "
          f"{count + 1} two-beat grants and E settled, both pipe reservations checked")
