"""Seeded field and timing combinations at the binary TXREQ leaf."""

import os
from random import Random

import pytest

from .scenario_windows import Windows, packet, run_windows


def random_packet(rng, uid, txn_id, address_high):
    """Generate distinguishable port vectors within a fixed request template."""
    target = rng.getrandbits(11)
    return packet(
        uid,
        qos=rng.getrandbits(4),
        tgtID=target,
        srcID=target ^ rng.randrange(1, 1 << 11),
        txnID=txn_id,
        opcode=0x46,
        size=3,
        addr=(address_high << 47) | (rng.getrandbits(44) << 3),
        mpam_partID=rng.getrandbits(9),
    )


@pytest.fixture
def random_flit_env(request, decoupled2_l_credit_reference_plan, decoupled2_l_credit_ut_seed):
    """Freeze all windows and replay data before the fixture drives the DUT."""
    rng = Random(decoupled2_l_credit_ut_seed)
    quiet_gaps = [0, 1, rng.randint(2, 4)]
    rng.shuffle(quiet_gaps)
    txn_ids = rng.sample(range(1 << 12), len(quiet_gaps))

    history = Windows()
    history.start()
    for pair, (gap, txn_id) in enumerate(zip(quiet_gaps, txn_ids, strict=True)):
        # One address-high witness per pair, with a randomly selected order.
        high = rng.getrandbits(1)
        first = random_packet(rng, 600 + 2 * pair, txn_id, high)
        second = random_packet(rng, 601 + 2 * pair, txn_id, high ^ 1)

        # Repeat the same bounded two-credit schedule without resetting.
        history.preload(2)
        history.send(first, after_ready=True)
        for _ in range(gap):
            history.cycle(ready=True, raw=first[1], after_ready=True)
        history.send(second, after_ready=False)
        history.cycle(raw=second[1], after_ready=False)
        history.cycle(raw=second[1], after_ready=False)

    plan = decoupled2_l_credit_reference_plan(history.freeze())
    requested_seed = int(os.environ.get("UCV_SEED", "1"))
    print(f"random generator seed={decoupled2_l_credit_ut_seed} pytest toffee_ut_seed={requested_seed!r}")
    print(f"planned state=2 quiet_gaps={quiet_gaps!r} txnIDs={txn_ids!r} windows={len(plan.windows)}")
    for window in plan.windows:
        if window.offer == "accept":
            print(
                f"planned accept edge={window.edge} UID={window.stimulus.request.uid} "
                f"flit={window.characterization.flit:#043x}"
            )
    return plan, request.getfixturevalue("decoupled2_l_credit_env")


@pytest.mark.random
@pytest.mark.scenario("SC-FLIT-FIELDS-SEQUENCE", "SC-FLIT-QUIET")
async def test_seeded_ordinary_flits_and_quiet_gaps(random_flit_env):
    """Compare full words, quiet windows and ordered completion across pairs."""
    await run_windows(random_flit_env)
