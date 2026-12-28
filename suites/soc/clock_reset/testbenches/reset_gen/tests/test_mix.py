import os
import random
import pytest
from suites.soc.clock_reset.testbenches.reset_gen.transactions import Levels


def generator(request):
    return random.Random(int(int(os.environ.get("UCV_SEED", "1"))))


START = (Levels(reset=1), None, None)
IDLE = (Levels(), None, None)


@pytest.mark.random
@pytest.mark.scenario("S-SELECT")
async def test_mix_select(reset_gen_env, request):
    """翻转非选源后置位选源，按极性表检查隔离与立即高，撤销四沿结束，重复24组并逐相比较。"""
    env = reset_gen_env
    rng = generator(request)
    seq = [START]
    for _ in range(24):
        seq.extend([IDLE]*4)
        mode = rng.randrange(2)
        for other in (0, 1, 0):
            pins = Levels(other, 1) if mode else Levels(dft_lgc_rst_n=1-other)
            seq.append((pins, "M-00", "M-00"))
        seq.append((Levels(0, 1, 0) if mode else Levels(reset=1), "M-01", "M-01"))
    await env.run("SELECT", seq + [IDLE]*4)


@pytest.mark.random
@pytest.mark.scenario("S-RELEASE")
async def test_mix_release(reset_gen_env, request):
    """撤销两沿再置位，从最后一次置位重新计三沿释放，第四沿确认，重复24组并逐相比较。"""
    env = reset_gen_env
    rng = generator(request)
    seq = [START]
    for _ in range(24):
        seq.extend([IDLE]*rng.randint(1, 2))
        seq.append((Levels(reset=1), "M-12", "M-12"))
        seq.extend([(Levels(), "M-10", "M-10")]*2)
        seq.append((Levels(), "M-10", "M-11"))
        seq.extend([(Levels(), "M-11", "M-11")]*rng.randint(1, 6))
        seq.append(START)
    await env.run("RELEASE", seq + [IDLE]*4)


@pytest.mark.random
@pytest.mark.scenario("S-SCAN")
async def test_mix_scan(reset_gen_env, request):
    """扫描下切换低有效输入，按反相表检查，退出核对背景并撤销四沿，重复24组并逐相比较。"""
    env = reset_gen_env
    rng = generator(request)
    seq = [START]
    for _ in range(24):
        seq.append(START)
        for _ in range(rng.randint(1, 6)):
            n = rng.randrange(2)
            cell = "M-21" if n else "M-20"
            seq.append((Levels(0, 0, n, 1), cell, cell))
        seq.append((Levels(), "M-22", "M-22"))
    await env.run("SCAN", seq + [IDLE]*4)
