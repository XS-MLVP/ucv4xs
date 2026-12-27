"""Probe wide-field combinations at the known two-state leaf boundary."""

import os
from itertools import product
from random import Random

import pytest

from suites.soc.mbist.testbenches.mbist_intf_l2.env import MbistLevels
from suites.soc.mbist.testbenches.mbist_intf_l2.transactions import FIELD_WIDTHS


def _wide_vectors(rng):
    mask_top = FIELD_WIDTHS["be"] - 1
    data_top = FIELD_WIDTHS["indata"] - 1
    for req, writeen, readen, ack in product((0, 1), repeat=4):
        # Hold controls through all eight mask/write/return high-bit combinations.
        for mask_high, write_high, return_high in product((0, 1), repeat=3):
            addr, addr_rd = rng.sample(range(1 << FIELD_WIDTHS["addr"]), 2)
            write_data = (write_high << data_top) | rng.getrandbits(data_top)
            return_data = (return_high << data_top) | rng.getrandbits(data_top)
            while return_data == write_data:
                return_data = (return_high << data_top) | rng.getrandbits(data_top)
            yield MbistLevels(
                array=0x25,
                all=0,
                req=req,
                writeen=writeen,
                be=(mask_high << mask_top) | rng.getrandbits(mask_top),
                addr=addr,
                indata=write_data,
                readen=readen,
                addr_rd=addr_rd,
                ack=ack,
                outdata=return_data,
            )


@pytest.fixture
def seeded_env(monkeypatch, request):
    """Check the actual argv used by the registered native fixture."""
    from suites.soc.mbist.dut import mbist_intf_l2

    seed = int(os.environ.get("UCV_SEED", os.environ.get("TOFFEE_SEED", "1")))
    expected_arg = f"+verilator+seed+{seed}"
    launch_args = []
    native_constructor = mbist_intf_l2.DutUnifiedBase

    def capture_launch(argv):
        launch_args.append(tuple(argv))
        return native_constructor(argv)

    with monkeypatch.context() as patch:
        patch.setattr(mbist_intf_l2, "DutUnifiedBase", capture_launch)
        mbist_intf_l2_env = request.getfixturevalue('mbist_intf_l2_env')

    assert len(launch_args) == 1
    seed_args = [arg for arg in launch_args[0] if arg.startswith("+verilator+seed+")]
    assert seed_args == [expected_arg]
    request.node.user_properties.append(("native_seed_arg", seed_args[0]))
    # UCAgent serializes this per-case declaration as declared_native_seed.
    request.node.user_properties.append(("toffee_ut_seed", seed))
    return mbist_intf_l2_env, seed


@pytest.mark.random
@pytest.mark.scenario(
    "SC-WRITE-MASK",
    "SC-WRITE-ADDR",
    "SC-WRITE-DATA",
    "SC-READ-ADDR",
    "SC-RETURN-DATA",
)
def test_parallel_wide_fields_across_control_levels(seeded_env, request):
    """Compare every field for mixed payloads in each fixed control cell."""
    mbist_intf_l2_env, generator_seed = seeded_env
    request.node.user_properties.append(("generator_seed", generator_seed))
    vectors = tuple(_wide_vectors(Random(generator_seed)))

    # The agent reads back all inputs and settles every full-width comparison
    # against the frozen drive plan (inferred leaf mapping).
    snapshots = mbist_intf_l2_env.execute(vectors)
    assert tuple(snapshot.window_id for snapshot in snapshots) == tuple(range(1, 129))
