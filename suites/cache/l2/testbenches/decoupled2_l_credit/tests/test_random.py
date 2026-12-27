"""Seeded legal histories for field, empty-send, and quiet-gap combinations."""

import os

from random import Random

import pytest

from .test_functional_templates import packet, run_windows, Windows
from suites.cache.l2.testbenches.decoupled2_l_credit.transactions import REQUEST_FIELDS


ROUNDS = 4
ORDINARY_PER_ROUND = 3
EMPTY_PER_ROUND = 2
QUIET_PER_ROUND = 2
TAIL_QUIET = 2


def random_packet(rng, uid):
    """Freeze one complete legal request with independent random field values."""
    fields = {
        name: rng.getrandbits(width)
        for name, width in REQUEST_FIELDS
    }
    return packet(uid, **fields)


def seeded_history(seed):
    """Build a bounded legal history before native DUT construction."""
    rng = Random(seed)
    history = Windows()
    expected_ordinary = {}
    empty_count = 0
    quiet_count = 0
    uid = 1000

    for _ in range(ROUNDS):
        history.start()
        credit = rng.randint(5, 7)
        history.preload(credit)

        # Two adjacent random payloads establish the first known raw word and
        # exercise consecutive full-width ordering before the mixed tail.
        for _ in range(2):
            state = rng.choice((2, 3))
            request, word = random_packet(rng, uid)
            uid += 1
            ingress = rng.choice((False, True))
            credit_after = credit if ingress else credit - 1
            history.send(
                (request, word),
                state=state,
                credit=ingress,
                after_ready=credit_after > 0,
            )
            expected_ordinary[request.uid] = word
            credit = credit_after
            last_word = word

        events = (
            ["ordinary"] * (ORDINARY_PER_ROUND - 2)
            + ["empty"] * EMPTY_PER_ROUND
            + ["quiet"] * QUIET_PER_ROUND
            + ["credit"]
        )
        rng.shuffle(events)

        for event in events:
            if event == "ordinary":
                state = rng.choice((2, 3))
                request, word = random_packet(rng, uid)
                uid += 1
                ingress = rng.choice((False, True))
                credit_after = credit if ingress else credit - 1
                history.send(
                    (request, word),
                    state=state,
                    credit=ingress,
                    after_ready=credit_after > 0,
                )
                expected_ordinary[request.uid] = word
                credit = credit_after
                last_word = word
            elif event == "empty":
                ingress = rng.choice((False, True))
                credit_after = credit if ingress else credit - 1
                history.empty(
                    credit=ingress,
                    after_ready=credit_after > 0,
                )
                credit = credit_after
                last_word = 0
                empty_count += 1
            elif event == "quiet":
                history.cycle(
                    ready=credit > 0,
                    pending=True,
                    raw=last_word,
                    after_ready=credit > 0,
                )
                quiet_count += 1
            else:
                history.cycle(
                    credit=True,
                    ready=credit > 0,
                    pending=True,
                    raw=last_word,
                    after_ready=True,
                )
                credit += 1

        for _ in range(TAIL_QUIET):
            history.cycle(
                ready=credit > 0,
                pending=True,
                raw=last_word,
                after_ready=credit > 0,
            )
            quiet_count += 1

    return (
        history.freeze(),
        expected_ordinary,
        empty_count,
        quiet_count,
    )


@pytest.fixture
def random_history_env(request, decoupled2_l_credit_reference_plan, decoupled2_l_credit_ut_seed):
    """Freeze every seeded window before requesting the native DUT fixture."""
    windows, ordinary, empty_count, quiet_count = seeded_history(decoupled2_l_credit_ut_seed)
    plan = decoupled2_l_credit_reference_plan(windows)
    requested_seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    if requested_seed is not None:
        assert decoupled2_l_credit_ut_seed == requested_seed
    print(
        f"random generator seed={decoupled2_l_credit_ut_seed} "
        f"pytest toffee_ut_seed={requested_seed!r} "
        f"ordinary={len(ordinary)} empty={empty_count} quiet={quiet_count}"
    )
    decoupled2_l_credit_env = request.getfixturevalue('decoupled2_l_credit_env')
    return plan, decoupled2_l_credit_env, ordinary, empty_count, quiet_count, decoupled2_l_credit_ut_seed


@pytest.mark.random
@pytest.mark.scenario(
    "SC-FLIT-FIELDS-SEQUENCE",
    "SC-FLIT-EMPTY-ORDINARY",
    "SC-FLIT-QUIET",
)
async def test_seeded_field_empty_and_quiet_history(random_history_env):
    """Compare random 162-bit payloads and mixed local histories end to end."""
    plan, decoupled2_l_credit_env, ordinary, empty_count, quiet_count, seed = random_history_env
    observations = await run_windows((plan, decoupled2_l_credit_env))

    accepted = {
        item.request_uid: item
        for item in observations
        if item.accepted
    }
    assert tuple(accepted) == tuple(ordinary)
    for uid, word in ordinary.items():
        assert accepted[uid].after.flit == word

    empty = [item for item in observations if item.send == "empty"]
    assert len(empty) == empty_count
    assert all(item.request_uid is None and item.after.flit == 0 for item in empty)

    quiet = [
        item
        for item in observations
        if (
            item.phase == "edge"
            and not item.before.reset
            and item.before.state == 2
            and not item.before.valid
            and not item.before.lcrdv
            and item.send == "none"
        )
    ]
    assert len(quiet) == quiet_count
    for item in quiet:
        assert not item.registered
        assert item.before.flitpend and item.after.flitpend
        assert item.before.flit == item.after.flit

    print(
        f"seed={seed} verified ordinary={len(accepted)} "
        f"empty={len(empty)} quiet={len(quiet)}"
    )
