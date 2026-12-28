"""Real-DUT Region VSet scenarios backed by the supplied Sail semantics."""
import os

import random

import pytest
from toffee import Scoreboard

from suites.backend.int_region.testbenches.region.checker import (
    check_fixed_mismatch,
    check_fixed_same,
    check_vsetivli_vl,
    check_vsetivli_vtype_fields,
)
from suites.backend.int_region.testbenches.region.model import VType, expected_fixed_vlmax, expected_vsetivli
from suites.backend.int_region.testbenches.region.transactions import VSetRequest, encode_vtype


@pytest.mark.api
@pytest.mark.scenario("SC-VSET-VTYPE")
@pytest.mark.parametrize("vsew", [0, 1, 2])
async def test_vsetivli_vtype_fields(region_env, region_check, vsew):
    """A legal VSETIVLI reports the requested vtype and legal result."""
    env = region_env
    ut_check = region_check
    request = VSetRequest(uid=0x10 + vsew, kind="vsetivli", vsew=vsew, avl=1)
    expected = expected_vsetivli(request)
    _, response = await env.execute(request)
    check_vsetivli_vtype_fields(request, expected, response, ut_check, env.coverage)
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-VSET-VL-AVL")
@pytest.mark.parametrize("rd_is_zero", [False, True], ids=["rd-nonzero", "rd-x0"])
async def test_vsetivli_vl_and_rd_writeback(region_env, region_check, rd_is_zero):
    """AVL=1 yields vl=1 and rd=x0 suppresses the integer register writeback."""
    env = region_env
    ut_check = region_check
    request = VSetRequest(
        uid=0x20 + int(rd_is_zero),
        kind="vsetivli",
        vsew=1,
        avl=1,
        rd_is_zero=rd_is_zero,
    )
    expected = expected_vsetivli(request)
    _, response = await env.execute(request)
    check_vsetivli_vl(request, expected, response, ut_check, env.coverage)
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-VSET-FIXED-SAME")
async def test_vsetvl_x0_x0_same_vlmax(region_env, region_check):
    """Fixed-VLMAX with unchanged e16,m1 preserves the established VL=1."""
    env = region_env
    ut_check = region_check
    setup_request = VSetRequest(uid=0x30, kind="vsetivli", vsew=1, avl=1)
    _, setup_response = await env.execute(setup_request)
    Scoreboard("fixed_vlmax_setup").check(
        expected={"to_vl_rf_valid": 1, "to_vl_rf_bits": 1, "pdest_vl": 1},
        actual={
            "to_vl_rf_valid": setup_response.to_vl_rf_valid,
            "to_vl_rf_bits": setup_response.to_vl_rf_bits,
            "pdest_vl": setup_response.pdest_vl,
        },
    )
    await env.finish()

    await env.seed_integer_register(0x20, encode_vtype(1, 0))
    request = VSetRequest(
        uid=0x31, kind="vsetvl_x0_x0", vsew=1, rd_is_zero=True
    )
    expected = expected_fixed_vlmax(
        request, old_vtype=VType(vsew=1, vlmul=0), old_vl=1
    )
    _, response = await env.execute(request)
    check_fixed_same(request, expected, response, ut_check, env.coverage)
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-VSET-FIXED-MISMATCH")
async def test_vsetvl_x0_x0_changed_vlmax(region_env, region_check):
    """Changing e16,m1 to e8,m1 in fixed-VLMAX form must not succeed legally."""
    env = region_env
    ut_check = region_check
    setup_request = VSetRequest(uid=0x40, kind="vsetivli", vsew=1, avl=1)
    _, setup_response = await env.execute(setup_request)
    Scoreboard("fixed_vlmax_setup").check(
        expected={"to_vl_rf_valid": 1, "to_vl_rf_bits": 1, "pdest_vl": 1},
        actual={
            "to_vl_rf_valid": setup_response.to_vl_rf_valid,
            "to_vl_rf_bits": setup_response.to_vl_rf_bits,
            "pdest_vl": setup_response.pdest_vl,
        },
    )
    await env.finish()

    await env.seed_integer_register(0x20, encode_vtype(0, 0))
    request = VSetRequest(
        uid=0x41, kind="vsetvl_x0_x0", vsew=0, rd_is_zero=True
    )
    expected = expected_fixed_vlmax(
        request, old_vtype=VType(vsew=1, vlmul=0), old_vl=1
    )
    _, response = await env.execute(request)
    check_fixed_mismatch(
        request,
        expected,
        old_vl=1,
        response=response,
        ut_check=ut_check,
        coverage=env.coverage,
    )
    await env.finish()


@pytest.mark.random
@pytest.mark.scenario("SC-VSET-VL-AVL")
async def test_vsetivli_vl_constrained_random(region_env, region_check, request):
    """Exercise replayable combinations of legal SEW, flags, AVL 0/1, and rd class."""
    env = region_env
    ut_check = region_check
    seed = int(os.environ.get("UCV_SEED", "1"))
    rng = random.Random(seed)
    for index in range(8):
        req = VSetRequest(
            uid=0x50 + index,
            kind="vsetivli",
            vsew=rng.choice((0, 1, 2)),
            vta=rng.randrange(2),
            vma=rng.randrange(2),
            avl=rng.choice((0, 1)),
            rd_is_zero=bool(rng.randrange(2)),
        )
        expected = expected_vsetivli(req)
        print(
            f"vset_random seed={seed} index={index} vsew={req.vsew} "
            f"vta={req.vta} vma={req.vma} avl={req.avl} "
            f"rd_is_zero={req.rd_is_zero} expected_vl={expected.vl}"
        )
        _, response = await env.execute(req)
        check_vsetivli_vl(req, expected, response, ut_check, env.coverage)
        await env.finish()
